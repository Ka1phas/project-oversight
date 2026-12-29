"""Project table access: the only place projects are read or written."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.accessors._ilike import ilike_pattern
from db.models.projects import Project
from db.models.users import utcnow


async def list_projects(
    session: AsyncSession,
    owner_id: UUID,
    *,
    status: str | None = None,
    category_id: UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[Project]:
    stmt = select(Project).where(Project.owner_id == owner_id)
    if status is not None:
        stmt = stmt.where(Project.status == status)
    if category_id is not None:
        stmt = stmt.where(Project.category_id == category_id)
    stmt = stmt.order_by(Project.position, Project.created_at).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return result.scalars().all()


async def search_projects(
    session: AsyncSession, owner_id: UUID, query: str, *, limit: int = 20
) -> Sequence[Project]:
    """Projects of every status whose name or description contains ``query``."""
    pattern = ilike_pattern(query)
    stmt = (
        select(Project)
        .where(
            Project.owner_id == owner_id,
            or_(
                Project.name.ilike(pattern, escape="\\"),
                Project.description.ilike(pattern, escape="\\"),
            ),
        )
        .order_by(Project.position, Project.created_at)
        .limit(limit)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def list_all_projects(session: AsyncSession, owner_id: UUID) -> Sequence[Project]:
    """Every project incl. archived, unpaginated — for the data export (phase 2.5 R8)."""
    result = await session.execute(
        select(Project).where(Project.owner_id == owner_id).order_by(Project.created_at)
    )
    return result.scalars().all()


async def get_project(session: AsyncSession, owner_id: UUID, project_id: UUID) -> Project | None:
    result = await session.execute(
        select(Project).where(Project.id == project_id, Project.owner_id == owner_id)
    )
    return result.scalars().first()


async def insert(session: AsyncSession, project: Project) -> Project:
    session.add(project)
    await session.commit()
    await session.refresh(project)
    return project


async def save(session: AsyncSession, project: Project) -> Project:
    project.updated_at = utcnow()
    await session.commit()
    await session.refresh(project)
    return project


async def delete(session: AsyncSession, project: Project) -> None:
    await session.delete(project)
    await session.commit()
