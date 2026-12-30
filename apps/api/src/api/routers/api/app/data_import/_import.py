"""The import itself (issue #14): validate a backup, then insert it in one transaction.

The confirmed semantics: the import refuses unless the instance is completely
empty (``instance_not_empty``), requires the export version it understands
(``unsupported_version``), validates every row up front and reports all
problems at once (``invalid_export``), and inserts everything in a single
transaction — any failure rolls back, nothing partial persists. Trash stamps
(``deleted_at``) travel with the rows, so the trash is restored 1:1.

Rows are validated with the SQLModel models themselves, so the export's full
model dumps round-trip through the same field constraints the API enforces.
``owner_id`` is rewritten to the importing user: a backup moves between
instances whose seeded user ids may differ. Insert order follows the foreign
keys; tasks are inserted in topological batches so parents (series templates,
subtask parents) land before their children.
"""

import base64
import binascii
from typing import Any

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import SQLModel, select

from db.models.categories import Category
from db.models.habit_entries import HabitEntry
from db.models.habits import Habit
from db.models.links import Link
from db.models.notes import Note
from db.models.projects import Project
from db.models.recurrence_rules import RecurrenceRule
from db.models.task_dependencies import TaskDependency
from db.models.tasks import Task
from db.models.users import User

from ..export import EXPORT_VERSION

# Insert order follows the foreign keys. The boolean marks owner-scoped models
# whose ``owner_id`` is rewritten to the importing user.
_TABLES: list[tuple[str, type[SQLModel], bool]] = [
    ("categories", Category, True),
    ("projects", Project, True),
    ("recurrence_rules", RecurrenceRule, True),
    ("tasks", Task, True),
    ("notes", Note, True),
    ("links", Link, True),
    ("task_dependencies", TaskDependency, False),
    ("habits", Habit, True),
    ("habit_entries", HabitEntry, False),
]

# How many row problems the error report lists before truncating.
_REPORT_LIMIT = 5


def _report(problems: list[str]) -> str:
    shown = problems[:_REPORT_LIMIT]
    suffix = f" · … and {len(problems) - _REPORT_LIMIT} more" if len(problems) > _REPORT_LIMIT else ""
    return "invalid_export: " + " · ".join(shown) + suffix


async def _ensure_empty(session: AsyncSession) -> None:
    """Refuse unless every data table is empty — the whole instance, all owners."""
    for _key, model, _owned in _TABLES:
        result = await session.execute(select(model.id).limit(1))
        if result.first() is not None:
            raise HTTPException(status_code=400, detail="instance_not_empty")


def _rows(payload: dict[str, Any], key: str, problems: list[str]) -> list[Any]:
    value = payload.get(key)
    if value is None:
        return []
    if not isinstance(value, list):
        problems.append(f"{key}: not a list")
        return []
    return value


def _validate_row(
    model: type[SQLModel],
    table: str,
    index: int,
    row: Any,
    problems: list[str],
    owner_id: Any = None,
) -> SQLModel | None:
    if not isinstance(row, dict):
        problems.append(f"{table}[{index}]: not an object")
        return None
    data = dict(row)
    # ``owner_id`` is rewritten to the importing user either way — a backup
    # moves between instances whose seeded user ids may differ — so inject it
    # before validating rather than requiring it in the payload.
    if owner_id is not None:
        data["owner_id"] = str(owner_id)
    # The export carries the project image as base64 next to the model dump.
    image_base64 = data.pop("image_base64", None) if model is Project else None
    try:
        obj = model.model_validate(data)
    except ValidationError as error:
        for problem in error.errors():
            location = ".".join(str(part) for part in problem["loc"])
            problems.append(f"{table}[{index}].{location}: {problem['msg']}")
        return None
    if model is Project and image_base64 is not None:
        if not isinstance(image_base64, str):
            problems.append(f"{table}[{index}].image_base64: not a string")
            return None
        try:
            obj.image = base64.b64decode(image_base64, validate=True)
        except (binascii.Error, ValueError):
            problems.append(f"{table}[{index}].image_base64: invalid base64")
            return None
    return obj


def _task_batches(tasks: list[Task], problems: list[str]) -> list[list[Task]] | None:
    """Topological batches so parents insert before children (flush between batches).

    A reference to a task outside the backup, or a cycle, never resolves and
    fails the import instead of silently dropping the reference.
    """
    remaining = list(tasks)
    inserted: set[Any] = set()
    batches: list[list[Task]] = []
    while remaining:
        batch = [
            task
            for task in remaining
            if (task.parent_id is None or task.parent_id in inserted)
            and (task.recurrence_parent_id is None or task.recurrence_parent_id in inserted)
        ]
        if not batch:
            problems.append("tasks: unresolvable parent references (missing or cyclic)")
            return None
        batches.append(batch)
        inserted.update(task.id for task in batch)
        remaining = [task for task in remaining if task.id not in inserted]
    return batches


async def import_backup(session: AsyncSession, user: User, payload: Any) -> dict[str, int]:
    """Validate and insert a backup; returns per-table row counts."""
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="invalid_export: not a JSON object")
    if payload.get("version") != EXPORT_VERSION:
        raise HTTPException(status_code=400, detail="unsupported_version")
    await _ensure_empty(session)

    problems: list[str] = []
    validated: dict[str, list[SQLModel]] = {}
    for key, model, owned in _TABLES:
        objects: list[SQLModel] = []
        for index, row in enumerate(_rows(payload, key, problems)):
            obj = _validate_row(model, key, index, row, problems, user.id if owned else None)
            if obj is not None:
                objects.append(obj)
        validated[key] = objects

    task_batches = _task_batches(validated["tasks"], problems)  # type: ignore[arg-type]
    if problems or task_batches is None:
        raise HTTPException(status_code=400, detail=_report(problems))

    try:
        for key in ("categories", "projects", "recurrence_rules"):
            for obj in validated[key]:
                session.add(obj)
        await session.flush()
        for batch in task_batches:
            for task in batch:
                session.add(task)
            await session.flush()
        for key in ("notes", "links", "task_dependencies", "habits"):
            for obj in validated[key]:
                session.add(obj)
        await session.flush()
        for obj in validated["habit_entries"]:
            session.add(obj)
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=400,
            detail="invalid_export: database rejected the rows (duplicate or dangling reference)",
        ) from None

    return {key: len(objects) for key, objects in validated.items()}
