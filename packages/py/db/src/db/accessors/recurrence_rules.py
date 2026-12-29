"""Recurrence rule table access."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.models.recurrence_rules import RecurrenceRule


async def list_rules(session: AsyncSession, owner_id: UUID) -> Sequence[RecurrenceRule]:
    result = await session.execute(
        select(RecurrenceRule).where(RecurrenceRule.owner_id == owner_id).order_by(RecurrenceRule.created_at)
    )
    return result.scalars().all()


async def get_rule(session: AsyncSession, owner_id: UUID, rule_id: UUID) -> RecurrenceRule | None:
    result = await session.execute(
        select(RecurrenceRule).where(RecurrenceRule.id == rule_id, RecurrenceRule.owner_id == owner_id)
    )
    return result.scalars().first()


async def insert(session: AsyncSession, rule: RecurrenceRule) -> RecurrenceRule:
    session.add(rule)
    await session.commit()
    await session.refresh(rule)
    return rule


async def save(session: AsyncSession, rule: RecurrenceRule) -> RecurrenceRule:
    await session.commit()
    await session.refresh(rule)
    return rule


async def delete(session: AsyncSession, rule: RecurrenceRule) -> None:
    await session.delete(rule)
    await session.commit()
