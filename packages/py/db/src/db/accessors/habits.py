"""Habit table access."""

from collections.abc import Sequence
from datetime import date, datetime, time, timezone
from uuid import UUID

from dateutil.rrule import rrulestr
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.accessors import habit_entries as entry_accessors
from db.models.habit_entries import HabitEntry
from db.models.habits import Habit


async def list_habits(
    session: AsyncSession,
    owner_id: UUID,
    *,
    include_archived: bool = False,
) -> Sequence[Habit]:
    stmt = select(Habit).where(Habit.owner_id == owner_id)
    if not include_archived:
        stmt = stmt.where(Habit.archived_at.is_(None))
    stmt = stmt.order_by(Habit.created_at)
    result = await session.execute(stmt)
    return result.scalars().all()


async def get_habit(session: AsyncSession, owner_id: UUID, habit_id: UUID) -> Habit | None:
    result = await session.execute(
        select(Habit).where(Habit.id == habit_id, Habit.owner_id == owner_id)
    )
    return result.scalars().first()


async def insert(session: AsyncSession, habit: Habit) -> Habit:
    session.add(habit)
    await session.commit()
    await session.refresh(habit)
    return habit


async def save(session: AsyncSession, habit: Habit) -> Habit:
    await session.commit()
    await session.refresh(habit)
    return habit


async def delete(session: AsyncSession, habit: Habit) -> None:
    # Entries follow via ON DELETE CASCADE.
    await session.delete(habit)
    await session.commit()


async def list_due_on(
    session: AsyncSession, owner_id: UUID, on_date: date
) -> Sequence[tuple[Habit, HabitEntry | None]]:
    """Active habits whose schedule occurs on ``on_date``, with that day's entry.

    The rule's dtstart is the habit's creation day (midnight UTC) — habits have
    no explicit start column; for the interval-1 presets the UI builds this only
    matters for rules with an INTERVAL, which the UI does not produce yet.
    """
    habits = await list_habits(session, owner_id)
    probe = datetime.combine(on_date, time.min, tzinfo=timezone.utc)
    due: list[tuple[Habit, HabitEntry | None]] = []
    for habit in habits:
        start = datetime.combine(habit.created_at.date(), time.min, tzinfo=timezone.utc)
        try:
            rule = rrulestr(habit.rrule, dtstart=start)
        except ValueError:
            continue
        if len(rule.between(probe, probe, inc=True)) == 0:
            continue
        entry = await entry_accessors.list_entries(session, habit.id, from_date=on_date, to_date=on_date)
        due.append((habit, entry[0] if len(entry) > 0 else None))
    return due
