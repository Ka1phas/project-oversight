"""Link table access: the only place links are read or written."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.accessors._visibility import link_visible
from db.models.links import Link


async def list_links(
    session: AsyncSession,
    owner_id: UUID,
    *,
    project_id: UUID | None = None,
    task_id: UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[Link]:
    stmt = select(Link).where(Link.owner_id == owner_id, link_visible())
    if project_id is not None:
        stmt = stmt.where(Link.project_id == project_id)
    if task_id is not None:
        stmt = stmt.where(Link.task_id == task_id)
    stmt = stmt.order_by(Link.created_at).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return result.scalars().all()


async def list_all_links(session: AsyncSession, owner_id: UUID) -> Sequence[Link]:
    """Every link incl. those of trashed parents, unpaginated — for the data export."""
    result = await session.execute(
        select(Link).where(Link.owner_id == owner_id).order_by(Link.created_at)
    )
    return result.scalars().all()


async def get_link(session: AsyncSession, owner_id: UUID, link_id: UUID) -> Link | None:
    result = await session.execute(
        select(Link).where(Link.id == link_id, Link.owner_id == owner_id, link_visible())
    )
    return result.scalars().first()


async def insert(session: AsyncSession, link: Link) -> Link:
    session.add(link)
    await session.commit()
    await session.refresh(link)
    return link


async def save(session: AsyncSession, link: Link) -> Link:
    await session.commit()
    await session.refresh(link)
    return link


async def delete(session: AsyncSession, link: Link) -> None:
    await session.delete(link)
    await session.commit()
