"""Category table access: the only place categories are read or written."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.models.categories import Category


async def list_categories(
    session: AsyncSession,
    owner_id: UUID,
    *,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[Category]:
    stmt = (
        select(Category)
        .where(Category.owner_id == owner_id)
        .order_by(Category.name)
        .limit(limit)
        .offset(offset)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def list_all_categories(session: AsyncSession, owner_id: UUID) -> Sequence[Category]:
    """Every category, unpaginated — for the data export (phase 2.5 R8)."""
    result = await session.execute(
        select(Category).where(Category.owner_id == owner_id).order_by(Category.name)
    )
    return result.scalars().all()


async def get_category(session: AsyncSession, owner_id: UUID, category_id: UUID) -> Category | None:
    result = await session.execute(
        select(Category).where(Category.id == category_id, Category.owner_id == owner_id)
    )
    return result.scalars().first()


async def insert(session: AsyncSession, category: Category) -> Category:
    session.add(category)
    await session.commit()
    await session.refresh(category)
    return category


async def save(session: AsyncSession, category: Category) -> Category:
    await session.commit()
    await session.refresh(category)
    return category


async def delete(session: AsyncSession, category: Category) -> None:
    await session.delete(category)
    await session.commit()
