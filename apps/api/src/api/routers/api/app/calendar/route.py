"""``GET /api/calendar``: the tasks touching a date range, for the calendar view.

Internal dates only — the Apple Calendar (CalDAV) sync of phase 3 writes the same
``scheduled_at`` / ``due_date`` fields this reads, so the view needs no change then.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from db.accessors import tasks as task_accessors

from .._deps import CurrentUserDep, SessionDep
from ..tasks import TaskOut

router = APIRouter(tags=["calendar"])


@router.get("", operation_id="get_calendar", summary="Tasks scheduled or due within a date range")
async def get_calendar(
    session: SessionDep,
    user: CurrentUserDep,
    from_date: Annotated[date, Query(alias="from")],
    to_date: Annotated[date, Query(alias="to")],
    utc_offset: Annotated[int, Query(alias="utc_offset")] = 0,
) -> list[TaskOut]:
    rows = await task_accessors.list_calendar_tasks(
        session, user.id, from_date=from_date, to_date=to_date, utc_offset_minutes=utc_offset
    )
    return [TaskOut.model_validate(row) for row in rows]
