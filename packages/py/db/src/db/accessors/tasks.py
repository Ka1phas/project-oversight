"""Task table access: the only place tasks are read or written."""

from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.models.tasks import Task
from db.models.users import utcnow


async def list_tasks(
    session: AsyncSession,
    owner_id: UUID,
    *,
    project_id: UUID | None = None,
    status: str | None = None,
    category_id: UUID | None = None,
    priority: str | None = None,
    due_before: date | None = None,
    due_after: date | None = None,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[Task]:
    stmt = select(Task).where(Task.owner_id == owner_id)
    if project_id is not None:
        stmt = stmt.where(Task.project_id == project_id)
    if status is not None:
        stmt = stmt.where(Task.status == status)
    if category_id is not None:
        stmt = stmt.where(Task.category_id == category_id)
    if priority is not None:
        stmt = stmt.where(Task.priority == priority)
    if due_before is not None:
        stmt = stmt.where(Task.due_date <= due_before)
    if due_after is not None:
        stmt = stmt.where(Task.due_date >= due_after)
    stmt = stmt.order_by(Task.status, Task.position, Task.created_at).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return result.scalars().all()


async def list_calendar_tasks(
    session: AsyncSession,
    owner_id: UUID,
    *,
    from_date: date,
    to_date: date,
) -> Sequence[Task]:
    """Tasks touching the inclusive date range, by scheduled moment or due date."""
    start = datetime.combine(from_date, time.min)
    end = datetime.combine(to_date + timedelta(days=1), time.min)
    stmt = (
        select(Task)
        .where(Task.owner_id == owner_id)
        .where(
            (Task.scheduled_at >= start)
            & (Task.scheduled_at < end)
            | (Task.due_date >= from_date)
            & (Task.due_date <= to_date)
        )
        .order_by(Task.scheduled_at, Task.due_date, Task.created_at)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def next_position(session: AsyncSession, owner_id: UUID, status: str) -> float:
    """The position appending a new task at the bottom of its kanban column."""
    result = await session.execute(
        select(func.coalesce(func.max(Task.position), 0.0)).where(
            Task.owner_id == owner_id, Task.status == status
        )
    )
    return float(result.one()[0]) + 1.0


async def get_task(session: AsyncSession, owner_id: UUID, task_id: UUID) -> Task | None:
    result = await session.execute(
        select(Task).where(Task.id == task_id, Task.owner_id == owner_id)
    )
    return result.scalars().first()


async def insert(session: AsyncSession, task: Task) -> Task:
    session.add(task)
    await session.commit()
    await session.refresh(task)
    return task


async def save(session: AsyncSession, task: Task) -> Task:
    task.updated_at = utcnow()
    if task.status == "done" and task.completed_at is None:
        task.completed_at = utcnow()
    elif task.status != "done":
        task.completed_at = None
    await session.commit()
    await session.refresh(task)
    return task


async def delete(session: AsyncSession, task: Task) -> None:
    await session.delete(task)
    await session.commit()
