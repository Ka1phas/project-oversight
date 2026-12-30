"""Notes: progress comments and standalone notes.

A note attaches to a project, a task, or neither (standalone). Commenting on progress
is appending notes; notes are append-oriented, so updates are allowed but the common
flow is adding a new one.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Text
from sqlmodel import Field, SQLModel

from .users import utcnow


class Note(SQLModel, table=True):
    __tablename__ = "notes"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    project_id: uuid.UUID | None = Field(default=None, foreign_key="projects.id", index=True, ondelete="SET NULL")
    task_id: uuid.UUID | None = Field(default=None, foreign_key="tasks.id", index=True, ondelete="SET NULL")
    body: str = Field(sa_type=Text)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    # Phase 2.6 (issue #13): trash. Set when the note is soft-deleted; notes of
    # a trashed project or task hide via the parent chain without their own stamp.
    deleted_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
