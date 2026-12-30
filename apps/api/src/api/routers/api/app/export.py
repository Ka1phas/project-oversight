"""``/api/export``: a JSON backup of all the user's data (phase 2.5 R8).

Every table is exported unpaginated and owner-scoped, including series
templates and archived rows. Project images are included base64-encoded so the
backup is complete; everything else serializes via the models' ``model_dump``.
"""

import base64
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter

from db.accessors import categories as category_accessors
from db.accessors import habit_entries as entry_accessors
from db.accessors import habits as habit_accessors
from db.accessors import links as link_accessors
from db.accessors import notes as note_accessors
from db.accessors import projects as project_accessors
from db.accessors import recurrence_rules as rule_accessors
from db.accessors import task_dependencies as dependency_accessors
from db.accessors import tasks as task_accessors
from db.models.projects import Project

from ._deps import CurrentUserDep, SessionDep

router = APIRouter(tags=["export"])

EXPORT_VERSION = 1


def _project_dict(project: Project) -> dict[str, Any]:
    # ``image`` is bytes: excluded from model_dump and added as base64 instead.
    data = project.model_dump(mode="json", exclude={"image"})
    data["image_base64"] = (
        base64.b64encode(project.image).decode("ascii") if project.image is not None else None
    )
    return data


@router.get("", operation_id="export_data", summary="Export all user data as JSON")
async def export_data(session: SessionDep, user: CurrentUserDep) -> dict[str, Any]:
    projects = await project_accessors.list_all_projects(session, user.id)
    return {
        "version": EXPORT_VERSION,
        "exported_at": datetime.now(UTC).isoformat(),
        "user": user.model_dump(mode="json"),
        "categories": [
            row.model_dump(mode="json")
            for row in await category_accessors.list_all_categories(session, user.id)
        ],
        "projects": [_project_dict(row) for row in projects],
        "tasks": [
            row.model_dump(mode="json") for row in await task_accessors.list_all_tasks(session, user.id)
        ],
        "notes": [
            row.model_dump(mode="json") for row in await note_accessors.list_all_notes(session, user.id)
        ],
        "links": [
            row.model_dump(mode="json") for row in await link_accessors.list_all_links(session, user.id)
        ],
        "task_dependencies": [
            row.model_dump(mode="json")
            for row in await dependency_accessors.list_all_for_owner(session, user.id)
        ],
        "recurrence_rules": [
            row.model_dump(mode="json") for row in await rule_accessors.list_rules(session, user.id)
        ],
        "habits": [
            row.model_dump(mode="json")
            for row in await habit_accessors.list_habits(session, user.id, include_archived=True)
        ],
        "habit_entries": [
            row.model_dump(mode="json") for row in await entry_accessors.list_all_entries(session, user.id)
        ],
    }
