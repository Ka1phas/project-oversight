"""User table access."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.models.users import DEFAULT_USER_ID, User


async def get_user(session: AsyncSession, user_id: UUID) -> User | None:
    result = await session.execute(select(User).where(User.id == user_id))
    return result.scalars().first()


async def get_default_user(session: AsyncSession) -> User | None:
    """The seeded phase-1 user; phase 4 replaces this with the gateway identity lookup."""
    return await get_user(session, DEFAULT_USER_ID)
