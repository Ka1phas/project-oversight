"""``/api/import`` (issue #14): the counterpart to ``/api/export``.

Accepts exactly what the export produces and restores it into an empty
instance — backup restore and migration to a fresh instance. Calendar
connections are deliberately not part of the backup (they hold secrets), so
they are reconfigured after an import; sync bookkeeping (tombstones) is
rebuilt by the next sync.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Body
from sqlmodel import SQLModel

from .._deps import CurrentUserDep, SessionDep
from ._import import import_backup

router = APIRouter(tags=["import"])


class ImportReportOut(SQLModel):
    """Per-table row counts of what the import inserted."""

    categories: int
    projects: int
    tasks: int
    notes: int
    links: int
    task_dependencies: int
    recurrence_rules: int
    habits: int
    habit_entries: int


@router.post(
    "",
    operation_id="import_data",
    summary="Import a JSON backup into an empty instance",
    status_code=201,
)
async def import_data(
    session: SessionDep,
    user: CurrentUserDep,
    payload: Annotated[dict[str, Any], Body()],
) -> ImportReportOut:
    counts = await import_backup(session, user, payload)
    return ImportReportOut(**counts)
