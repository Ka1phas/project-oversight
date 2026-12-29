"""``/api/habits``: habit CRUD, check-ins, and stats (phase 2)."""

from datetime import UTC, date, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from db.accessors import habit_entries as entry_accessors
from db.accessors import habits as habit_accessors
from db.models.habits import Habit

from ._deps import CurrentUserDep, SessionDep
from ._rrule import valid_rrule

router = APIRouter(tags=["habits"])

EntryStatus = Literal["done", "skipped"]


class HabitCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    rrule: str = Field(min_length=1, max_length=200)
    color: str = Field(default="#6366f1", max_length=7)


class HabitPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    rrule: str | None = Field(default=None, min_length=1, max_length=200)
    color: str | None = Field(default=None, max_length=7)
    archived: bool | None = None


class HabitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    rrule: str
    color: str
    archived_at: datetime | None
    created_at: datetime


class EntryCreate(BaseModel):
    entry_date: date
    status: EntryStatus
    note: str | None = None


class EntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    habit_id: UUID
    entry_date: date
    status: EntryStatus
    note: str | None
    created_at: datetime


class StatsOut(BaseModel):
    current_streak: int
    longest_streak: int
    done_last_30_days: int
    completion_rate_30d: float
    total_entries: int


async def _owned_habit(session: SessionDep, user: CurrentUserDep, habit_id: UUID) -> Habit:
    habit = await habit_accessors.get_habit(session, user.id, habit_id)
    if habit is None:
        raise HTTPException(status_code=404, detail="habit_not_found")
    return habit


@router.get("", operation_id="list_habits", summary="List habits")
async def list_habits(
    session: SessionDep,
    user: CurrentUserDep,
    include_archived: bool = False,
) -> list[HabitOut]:
    rows = await habit_accessors.list_habits(session, user.id, include_archived=include_archived)
    return [HabitOut.model_validate(row) for row in rows]


@router.post("", operation_id="create_habit", status_code=201, summary="Create a habit")
async def create_habit(payload: HabitCreate, session: SessionDep, user: CurrentUserDep) -> HabitOut:
    if not valid_rrule(payload.rrule):
        raise HTTPException(status_code=400, detail="invalid_rrule")
    habit = Habit(owner_id=user.id, **payload.model_dump())
    return HabitOut.model_validate(await habit_accessors.insert(session, habit))


@router.get("/{habit_id}", operation_id="get_habit", summary="Get one habit")
async def get_habit(habit_id: UUID, session: SessionDep, user: CurrentUserDep) -> HabitOut:
    return HabitOut.model_validate(await _owned_habit(session, user, habit_id))


@router.patch("/{habit_id}", operation_id="update_habit", summary="Update or archive a habit")
async def update_habit(
    habit_id: UUID, payload: HabitPatch, session: SessionDep, user: CurrentUserDep
) -> HabitOut:
    habit = await _owned_habit(session, user, habit_id)
    if payload.rrule is not None and not valid_rrule(payload.rrule):
        raise HTTPException(status_code=400, detail="invalid_rrule")
    changes = payload.model_dump(exclude_unset=True)
    archived = changes.pop("archived", None)
    for key, value in changes.items():
        setattr(habit, key, value)
    if archived is not None:
        habit.archived_at = datetime.now(UTC) if archived else None
    return HabitOut.model_validate(await habit_accessors.save(session, habit))


@router.delete("/{habit_id}", operation_id="delete_habit", status_code=204, summary="Delete a habit and its entries")
async def delete_habit(habit_id: UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    await habit_accessors.delete(session, await _owned_habit(session, user, habit_id))
    return Response(status_code=204)


@router.get("/{habit_id}/entries", operation_id="list_habit_entries", summary="A habit's check-ins")
async def list_habit_entries(
    habit_id: UUID,
    session: SessionDep,
    user: CurrentUserDep,
    from_date: Annotated[date | None, Query(alias="from")] = None,
    to_date: Annotated[date | None, Query(alias="to")] = None,
) -> list[EntryOut]:
    await _owned_habit(session, user, habit_id)
    rows = await entry_accessors.list_entries(session, habit_id, from_date=from_date, to_date=to_date)
    return [EntryOut.model_validate(row) for row in rows]


@router.post("/{habit_id}/entries", operation_id="check_in_habit", status_code=201, summary="Check in a day (upsert)")
async def check_in_habit(
    habit_id: UUID, payload: EntryCreate, session: SessionDep, user: CurrentUserDep
) -> EntryOut:
    await _owned_habit(session, user, habit_id)
    entry = await entry_accessors.check_in(
        session, habit_id, payload.entry_date, payload.status, payload.note
    )
    return EntryOut.model_validate(entry)


@router.get("/{habit_id}/stats", operation_id="get_habit_stats", summary="Streaks and completion rate")
async def get_habit_stats(habit_id: UUID, session: SessionDep, user: CurrentUserDep) -> StatsOut:
    await _owned_habit(session, user, habit_id)
    entries = await entry_accessors.list_entries(session, habit_id)
    return StatsOut(**entry_accessors.compute_stats(entries, date.today()))
