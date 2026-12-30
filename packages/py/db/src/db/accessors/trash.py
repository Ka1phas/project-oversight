"""Trash access (issue #13): listing, restore, and the 30-day purge.

Trash semantics: an entity is soft-deleted by stamping ``deleted_at``; it hides
from every normal view together with its package (children hide via the parent
chain, see ``_visibility``). The trash list shows stamped rows whose parent
chain is currently intact — every listed row can be restored effectively.
Rows stamped under an already-trashed parent appear once the parent is restored.

The purge hard-deletes rows stamped longer than ``older_than_days`` together
with their package: an expired project takes its tasks, notes and links; an
expired task takes its notes and links. Children first, so the ON DELETE SET
NULL foreign keys never fire mid-purge.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import and_, delete as sa_delete, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.accessors._visibility import project_trashed, task_ancestors_ok, task_trashed
from db.accessors import calendar_tombstones as tombstone_accessors
from db.models.links import Link
from db.models.notes import Note
from db.models.projects import Project
from db.models.tasks import Task
from db.models.users import utcnow

TrashKind = Literal["project", "task", "note"]

TRASH_RETENTION_DAYS = 30


@dataclass
class TrashEntry:
    """One stamped row in the trash list."""

    kind: TrashKind
    id: UUID
    title: str
    deleted_at: datetime


def _note_preview(note: Note) -> str:
    body = note.body.replace("\n", " ").strip()
    return body[:80] + ("…" if len(body) > 80 else "")


async def list_trash(session: AsyncSession, owner_id: UUID) -> list[TrashEntry]:
    """Stamped rows whose parent chain is intact, newest first."""
    entries: list[TrashEntry] = []

    projects = await session.execute(
        select(Project).where(
            Project.owner_id == owner_id, Project.deleted_at.is_not(None)
        )
    )
    for project in projects.scalars().all():
        entries.append(
            TrashEntry("project", project.id, project.name, project.deleted_at)  # type: ignore[arg-type]
        )

    tasks = await session.execute(
        select(Task).where(
            Task.owner_id == owner_id,
            Task.deleted_at.is_not(None),
            task_ancestors_ok(),
        )
    )
    for task in tasks.scalars().all():
        entries.append(TrashEntry("task", task.id, task.title, task.deleted_at))  # type: ignore[arg-type]

    notes = await session.execute(
        select(Note).where(
            Note.owner_id == owner_id,
            Note.deleted_at.is_not(None),
            or_(Note.project_id.is_(None), ~project_trashed(Note.project_id)),
            or_(Note.task_id.is_(None), ~task_trashed(Note.task_id)),
        )
    )
    for note in notes.scalars().all():
        entries.append(TrashEntry("note", note.id, _note_preview(note), note.deleted_at))  # type: ignore[arg-type]

    entries.sort(key=lambda entry: entry.deleted_at, reverse=True)
    return entries


async def restore(
    session: AsyncSession, owner_id: UUID, kind: TrashKind, item_id: UUID
) -> bool:
    """Clear the stamp of one trashed row; False when it is not (or no longer) trashed."""
    model = {"project": Project, "task": Task, "note": Note}[kind]
    result = await session.execute(
        select(model).where(
            model.id == item_id,  # type: ignore[attr-defined]
            model.owner_id == owner_id,  # type: ignore[attr-defined]
            model.deleted_at.is_not(None),  # type: ignore[attr-defined]
        )
    )
    row = result.scalars().first()
    if row is None:
        return False
    row.deleted_at = None  # type: ignore[attr-defined]
    await session.commit()
    return True


async def purge_expired(
    session: AsyncSession,
    *,
    older_than_days: int = TRASH_RETENTION_DAYS,
    now: datetime | None = None,
) -> dict[str, int]:
    """Hard-delete rows stamped longer than ``older_than_days`` plus their package.

    Runs across all owners (maintenance, not a user action). Returns per-table
    delete counts for logging and tests.
    """
    cutoff = (now or utcnow()) - timedelta(days=older_than_days)

    expired_projects = select(Project.id).where(
        Project.deleted_at.is_not(None), Project.deleted_at < cutoff
    )
    # Expired tasks on their own stamp PLUS every task of an expired project
    # (the package — those carry no stamp of their own) PLUS, issue #12, the
    # subtasks of expired tasks (one level, so a single unroll suffices).
    base_expired_tasks = select(Task.id).where(
        or_(
            and_(Task.deleted_at.is_not(None), Task.deleted_at < cutoff),
            Task.project_id.in_(expired_projects),
        )
    )
    expired_tasks = select(Task.id).where(
        or_(Task.id.in_(base_expired_tasks), Task.parent_id.in_(base_expired_tasks))
    )

    counts: dict[str, int] = {}

    result = await session.execute(
        sa_delete(Link).where(
            or_(Link.project_id.in_(expired_projects), Link.task_id.in_(expired_tasks))
        )
    )
    counts["links"] = result.rowcount  # type: ignore[assignment]

    result = await session.execute(
        sa_delete(Note).where(
            or_(
                Note.project_id.in_(expired_projects),
                Note.task_id.in_(expired_tasks),
                and_(Note.deleted_at.is_not(None), Note.deleted_at < cutoff),
            )
        )
    )
    counts["notes"] = result.rowcount  # type: ignore[assignment]

    # Issue #9: before the task rows disappear, record tombstones for their
    # calendar identities so the sync can still delete the iCloud events.
    tasks_to_purge = await session.execute(select(Task).where(Task.id.in_(expired_tasks)))
    counts["tombstones"] = await tombstone_accessors.record_for_tasks(
        session, tasks_to_purge.scalars().all()
    )

    result = await session.execute(sa_delete(Task).where(Task.id.in_(expired_tasks)))
    counts["tasks"] = result.rowcount  # type: ignore[assignment]

    result = await session.execute(sa_delete(Project).where(Project.id.in_(expired_projects)))
    counts["projects"] = result.rowcount  # type: ignore[assignment]

    await session.commit()
    return counts
