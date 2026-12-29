"""Habits (phase 2): recurring activities tracked with binary check-ins.

The schedule is an RFC 5545 recurrence string like a task rule's. Entries are
binary (``done`` / ``skipped``) per the design review; streaks and completion
rates are computed from entries, never stored.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Text
from sqlmodel import Field, SQLModel

from .users import utcnow


class Habit(SQLModel, table=True):
    __tablename__ = "habits"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    name: str = Field(max_length=200)
    description: str | None = Field(default=None, sa_type=Text)
    rrule: str = Field(max_length=200)
    color: str = Field(default="#6366f1", max_length=7)
    archived_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
