"""Habit entry access and the derived statistics.

Streak definitions (deliberately simple, documented in docs/DESIGN.md):
- current streak: consecutive calendar days with a ``done`` entry, counted back
  from today — or from yesterday when today is still open;
- longest streak: the longest run of consecutive ``done`` days over all entries;
- completion rate: ``done`` entries in the last 30 days divided by 30.
A ``skipped`` or missing day breaks a streak.
"""

from collections.abc import Sequence
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.models.habit_entries import HabitEntry
from db.models.habits import Habit


async def list_entries(
    session: AsyncSession,
    habit_id: UUID,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
) -> Sequence[HabitEntry]:
    stmt = select(HabitEntry).where(HabitEntry.habit_id == habit_id)
    if from_date is not None:
        stmt = stmt.where(HabitEntry.entry_date >= from_date)
    if to_date is not None:
        stmt = stmt.where(HabitEntry.entry_date <= to_date)
    stmt = stmt.order_by(HabitEntry.entry_date)
    result = await session.execute(stmt)
    return result.scalars().all()


async def list_all_entries(session: AsyncSession, owner_id: UUID) -> Sequence[HabitEntry]:
    """Every entry of the owner's habits, unpaginated — for the data export (phase 2.5 R8)."""
    stmt = (
        select(HabitEntry)
        .join(Habit, HabitEntry.habit_id == Habit.id)
        .where(Habit.owner_id == owner_id)
        .order_by(HabitEntry.entry_date)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def get_entry(session: AsyncSession, entry_id: UUID) -> HabitEntry | None:
    result = await session.execute(select(HabitEntry).where(HabitEntry.id == entry_id))
    return result.scalars().first()


async def check_in(
    session: AsyncSession,
    habit_id: UUID,
    entry_date: date,
    status: str,
    note: str | None,
) -> HabitEntry:
    """Upsert the day's entry: a second check-in updates instead of duplicating."""
    result = await session.execute(
        select(HabitEntry).where(HabitEntry.habit_id == habit_id, HabitEntry.entry_date == entry_date)
    )
    entry = result.scalars().first()
    if entry is None:
        entry = HabitEntry(habit_id=habit_id, entry_date=entry_date, status=status, note=note)
        session.add(entry)
    else:
        entry.status = status
        entry.note = note
    await session.commit()
    await session.refresh(entry)
    return entry


async def delete(session: AsyncSession, entry: HabitEntry) -> None:
    await session.delete(entry)
    await session.commit()


def compute_stats(entries: Sequence[HabitEntry], today: date) -> dict[str, int | float]:
    done_days = sorted({entry.entry_date for entry in entries if entry.status == "done"})
    done_set = set(done_days)

    # Current streak: back from today, or from yesterday when today is still open.
    cursor = today if today in done_set else today - timedelta(days=1)
    current = 0
    while cursor in done_set:
        current += 1
        cursor -= timedelta(days=1)

    longest = 0
    run = 0
    previous: date | None = None
    for day in done_days:
        run = run + 1 if previous is not None and day - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = day

    window_start = today - timedelta(days=29)
    done_last_30 = sum(1 for day in done_days if day >= window_start)

    return {
        "current_streak": current,
        "longest_streak": longest,
        "done_last_30_days": done_last_30,
        "completion_rate_30d": round(done_last_30 / 30, 3),
        "total_entries": len(entries),
    }
