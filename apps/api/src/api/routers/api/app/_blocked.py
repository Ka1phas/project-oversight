"""Attach active-blocker titles to TaskOut serializations (issue #15).

Duck-typed on purpose: importing TaskOut here would create a circular import
with the tasks router, which uses this helper.
"""

from typing import TYPE_CHECKING, Any

from sqlalchemy.ext.asyncio import AsyncSession

from db.accessors import task_dependencies as dependency_accessors

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .tasks import TaskOut


async def attach_blocked(session: AsyncSession, outs: Sequence[Any]) -> None:
    """Set ``out.blocked_by`` (active blocker titles) on each TaskOut in place."""
    ids = [out.id for out in outs]
    titles = await dependency_accessors.blocked_titles_map(session, ids)
    for out in outs:
        out.blocked_by = titles.get(out.id, [])
