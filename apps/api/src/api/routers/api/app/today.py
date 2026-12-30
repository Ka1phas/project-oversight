"""``GET /api/today``: the aggregated "what must I do today" view.

The client sends its local date and UTC offset (JS ``getTimezoneOffset()``), so
"today" is the user's day, not the server's. Tasks are partitioned into
overdue / scheduled today / due today (each task in at most one group, open and
non-template only); habits are the active ones whose rule occurs on the date,
each with that day's check-in entry if any.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel

from db.accessors import habits as habit_accessors
from db.accessors import tasks as task_accessors

from ._blocked import attach_blocked
from ._deps import CurrentUserDep, SessionDep
from .habits import EntryOut, HabitOut
from .tasks import TaskOut

router = APIRouter(tags=["today"])


class HabitTodayOut(BaseModel):
    habit: HabitOut
    entry: EntryOut | None


class TodayOut(BaseModel):
    date: date
    overdue: list[TaskOut]
    scheduled_today: list[TaskOut]
    due_today: list[TaskOut]
    habits: list[HabitTodayOut]


@router.get("", operation_id="get_today", summary="Open tasks and due habits for the user's today")
async def get_today(
    session: SessionDep,
    user: CurrentUserDep,
    on_date: Annotated[date, Query(alias="date")],
    utc_offset: Annotated[int, Query(alias="utc_offset")] = 0,
) -> TodayOut:
    groups = await task_accessors.list_today(session, user.id, on_date, utc_offset)
    due_habits = await habit_accessors.list_due_on(session, user.id, on_date)
    overdue = [TaskOut.model_validate(task) for task in groups["overdue"]]
    scheduled_today = [TaskOut.model_validate(task) for task in groups["scheduled_today"]]
    due_today = [TaskOut.model_validate(task) for task in groups["due_today"]]
    # Issue #15: attach active-blocker titles for the today badges.
    await attach_blocked(session, [*overdue, *scheduled_today, *due_today])
    return TodayOut(
        date=on_date,
        overdue=overdue,
        scheduled_today=scheduled_today,
        due_today=due_today,
        habits=[
            HabitTodayOut(
                habit=HabitOut.model_validate(habit),
                entry=EntryOut.model_validate(entry) if entry is not None else None,
            )
            for habit, entry in due_habits
        ],
    )
