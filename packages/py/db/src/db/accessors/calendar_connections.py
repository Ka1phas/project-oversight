"""Calendar connection table access (phase 3a): one connection per owner."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.models.calendar_connections import CalendarConnection
from db.models.users import utcnow


async def get_connection(
    session: AsyncSession, owner_id: UUID
) -> CalendarConnection | None:
    result = await session.execute(
        select(CalendarConnection).where(CalendarConnection.owner_id == owner_id)
    )
    return result.scalars().first()


async def list_all(session: AsyncSession) -> Sequence[CalendarConnection]:
    """Every connection across owners — for the automatic background sync (issue #7)."""
    result = await session.execute(select(CalendarConnection).order_by(CalendarConnection.created_at))
    return result.scalars().all()


async def save_connection(
    session: AsyncSession, connection: CalendarConnection
) -> CalendarConnection:
    """Insert or update the owner's single connection row."""
    existing = await get_connection(session, connection.owner_id)
    if existing is None:
        session.add(connection)
    else:
        existing.username = connection.username
        existing.password_encrypted = connection.password_encrypted
        existing.calendar_url = connection.calendar_url
        existing.calendar_displayname = connection.calendar_displayname
        existing.updated_at = utcnow()
        connection = existing
    await session.commit()
    await session.refresh(connection)
    return connection


async def delete_connection(session: AsyncSession, connection: CalendarConnection) -> None:
    await session.delete(connection)
    await session.commit()
