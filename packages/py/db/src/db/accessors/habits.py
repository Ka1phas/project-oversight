"""Habit table access."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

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
