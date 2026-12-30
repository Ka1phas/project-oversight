"""Calendar tombstone table access (issue #9): event identities of hard-deleted tasks."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.models.calendar_tombstones import CalendarTombstone
from db.models.tasks import Task


async def record_for_tasks(session: AsyncSession, tasks: Sequence[Task]) -> int:
    """Record a tombstone for every task that still carries an event identity.

    Called by the trash purge BEFORE the task rows are hard-deleted, so the
    sync can still delete their iCloud events afterwards. Returns the number
    of tombstones recorded.
    """
    recorded = 0
    for task in tasks:
        if task.calendar_event_uid is None:
            continue
        session.add(
            CalendarTombstone(owner_id=task.owner_id, calendar_event_uid=task.calendar_event_uid)
        )
        recorded += 1
    return recorded


async def list_for_owner(
    session: AsyncSession, owner_id: UUID
) -> Sequence[CalendarTombstone]:
    result = await session.execute(
        select(CalendarTombstone)
        .where(CalendarTombstone.owner_id == owner_id)
        .order_by(CalendarTombstone.created_at)
    )
    return result.scalars().all()


async def remove(session: AsyncSession, tombstone: CalendarTombstone) -> None:
    await session.delete(tombstone)
    await session.commit()
