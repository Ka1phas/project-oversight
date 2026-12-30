"""Task dependency table access (issue #15): "blocked by" edges.

The block is dynamic: a blocker only blocks while it is visible and not done
(``blocked_titles_map``), so done or trashed blockers stop blocking without
deleting the edge. Subtasks never take part (API guard), so blocker visibility
here is the top-level variant (own stamp + project chain).
"""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlmodel import select

from db.accessors._visibility import project_trashed, top_level_task_visible
from db.models.task_dependencies import TaskDependency
from db.models.tasks import Task


async def blocked_titles_map(
    session: AsyncSession, task_ids: Sequence[UUID]
) -> dict[UUID, list[str]]:
    """Active blockers per task: titles of visible, not-done blockers.

    One query for any number of tasks — used to attach ``blocked_by`` to
    TaskOut serializations in lists and detail views.
    """
    if not task_ids:
        return {}
    blocker = aliased(Task)
    result = await session.execute(
        select(TaskDependency.task_id, blocker.title)
        .join(blocker, TaskDependency.blocked_by_id == blocker.id)
        .where(
            TaskDependency.task_id.in_(task_ids),
            top_level_task_visible(blocker),
            blocker.status != "done",
        )
        .order_by(TaskDependency.created_at)
    )
    titles: dict[UUID, list[str]] = {}
    for task_id, title in result.all():
        titles.setdefault(task_id, []).append(title)
    return titles


async def would_create_cycle(session: AsyncSession, task_id: UUID, blocked_by_id: UUID) -> bool:
    """True when adding ``task_id`` blocked-by ``blocked_by_id`` closes a cycle.

    BFS from the new blocker following "blocked by" edges; reaching the task
    means the new edge would close a loop. Self-dependency counts as a cycle.
    """
    if task_id == blocked_by_id:
        return True
    frontier = [blocked_by_id]
    seen = {blocked_by_id}
    while frontier:
        result = await session.execute(
            select(TaskDependency.blocked_by_id).where(TaskDependency.task_id.in_(frontier))
        )
        next_frontier = [row[0] for row in result.all() if row[0] not in seen]
        if task_id in next_frontier:
            return True
        seen.update(next_frontier)
        frontier = next_frontier
    return False


async def get_edge(
    session: AsyncSession, task_id: UUID, blocked_by_id: UUID
) -> TaskDependency | None:
    result = await session.execute(
        select(TaskDependency).where(
            TaskDependency.task_id == task_id,
            TaskDependency.blocked_by_id == blocked_by_id,
        )
    )
    return result.scalars().first()


async def add(session: AsyncSession, task_id: UUID, blocked_by_id: UUID) -> TaskDependency:
    edge = TaskDependency(task_id=task_id, blocked_by_id=blocked_by_id)
    session.add(edge)
    await session.commit()
    await session.refresh(edge)
    return edge


async def remove(session: AsyncSession, task_id: UUID, blocked_by_id: UUID) -> bool:
    edge = await get_edge(session, task_id, blocked_by_id)
    if edge is None:
        return False
    await session.delete(edge)
    await session.commit()
    return True


async def list_for_task(
    session: AsyncSession, task_id: UUID
) -> tuple[Sequence[Task], Sequence[Task]]:
    """(blocked_by, blocking): the visible tasks on both sides of the edges.

    Both sides are top-level tasks (subtasks are rejected at the API), so the
    top-level visibility expression applies. Done blockers are included — the
    detail UI shows them as satisfied.
    """
    blocker = aliased(Task)
    blocked = aliased(Task)
    blocked_by = await session.execute(
        select(blocker)
        .join(TaskDependency, TaskDependency.blocked_by_id == blocker.id)
        .where(TaskDependency.task_id == task_id, top_level_task_visible(blocker))
        .order_by(TaskDependency.created_at)
    )
    blocking = await session.execute(
        select(blocked)
        .join(TaskDependency, TaskDependency.task_id == blocked.id)
        .where(TaskDependency.blocked_by_id == task_id, top_level_task_visible(blocked))
        .order_by(TaskDependency.created_at)
    )
    return blocked_by.scalars().all(), blocking.scalars().all()


async def list_all_for_owner(session: AsyncSession, owner_id: UUID) -> Sequence[TaskDependency]:
    """The owner's edges (via their tasks), unpaginated — for the data export."""
    result = await session.execute(
        select(TaskDependency)
        .join(Task, TaskDependency.task_id == Task.id)
        .where(Task.owner_id == owner_id)
        .order_by(TaskDependency.created_at)
    )
    return result.scalars().all()
