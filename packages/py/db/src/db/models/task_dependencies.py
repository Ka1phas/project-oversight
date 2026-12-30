"""Task dependencies (issue #15): "blocked by" edges between tasks.

An edge (``task_id`` → ``blocked_by_id``) means the task is blocked by the
other one. The block is computed dynamically: a blocker only blocks while it
is visible (not trashed) and not done — done or trashed blockers stop blocking
without deleting the edge, so reopening or restoring a blocker re-blocks.
Hard deletes (the trash purge) remove edges via ON DELETE CASCADE.

Cycles are prevented at the API when an edge is added. Subtasks (issue #12)
never take part in dependencies.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, UniqueConstraint
from sqlmodel import Field, SQLModel

from .users import utcnow


class TaskDependency(SQLModel, table=True):
    __tablename__ = "task_dependencies"
    __table_args__ = (
        UniqueConstraint("task_id", "blocked_by_id", name="uq_task_dependencies_pair"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    task_id: uuid.UUID = Field(foreign_key="tasks.id", ondelete="CASCADE", index=True)
    blocked_by_id: uuid.UUID = Field(foreign_key="tasks.id", ondelete="CASCADE", index=True)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
