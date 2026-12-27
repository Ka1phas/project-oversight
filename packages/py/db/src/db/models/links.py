"""Links: knowledge sources attached to a project or a task.

Instructions for how to do a task live in ``tasks.instructions``; the references and
documentation behind them live here as titled URLs with an optional note on why the
link matters.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Text
from sqlmodel import Field, SQLModel

from .users import utcnow


class Link(SQLModel, table=True):
    __tablename__ = "links"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    project_id: uuid.UUID | None = Field(default=None, foreign_key="projects.id", index=True, ondelete="SET NULL")
    task_id: uuid.UUID | None = Field(default=None, foreign_key="tasks.id", index=True, ondelete="SET NULL")
    url: str = Field(max_length=2000)
    title: str | None = Field(default=None, max_length=300)
    note: str | None = Field(default=None, sa_type=Text)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
