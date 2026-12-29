"""Note table access: the only place notes are read or written."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.accessors._ilike import ilike_pattern
from db.models.notes import Note
from db.models.users import utcnow


async def list_notes(
    session: AsyncSession,
    owner_id: UUID,
    *,
    project_id: UUID | None = None,
    task_id: UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[Note]:
    stmt = select(Note).where(Note.owner_id == owner_id)
    if project_id is not None:
        stmt = stmt.where(Note.project_id == project_id)
    if task_id is not None:
        stmt = stmt.where(Note.task_id == task_id)
    stmt = stmt.order_by(Note.created_at).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return result.scalars().all()


async def search_notes(
    session: AsyncSession, owner_id: UUID, query: str, *, limit: int = 20
) -> Sequence[Note]:
    """Notes whose body contains ``query`` (case-insensitive)."""
    pattern = ilike_pattern(query)
    stmt = (
        select(Note)
        .where(Note.owner_id == owner_id, Note.body.ilike(pattern, escape="\\"))
        .order_by(Note.created_at)
        .limit(limit)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def list_all_notes(session: AsyncSession, owner_id: UUID) -> Sequence[Note]:
    """Every note, unpaginated — for the data export (phase 2.5 R8)."""
    result = await session.execute(
        select(Note).where(Note.owner_id == owner_id).order_by(Note.created_at)
    )
    return result.scalars().all()


async def get_note(session: AsyncSession, owner_id: UUID, note_id: UUID) -> Note | None:
    result = await session.execute(
        select(Note).where(Note.id == note_id, Note.owner_id == owner_id)
    )
    return result.scalars().first()


async def insert(session: AsyncSession, note: Note) -> Note:
    session.add(note)
    await session.commit()
    await session.refresh(note)
    return note


async def save(session: AsyncSession, note: Note) -> Note:
    note.updated_at = utcnow()
    await session.commit()
    await session.refresh(note)
    return note


async def delete(session: AsyncSession, note: Note) -> None:
    await session.delete(note)
    await session.commit()
