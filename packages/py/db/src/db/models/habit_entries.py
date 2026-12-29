"""Habit check-ins (phase 2): one entry per habit and day.

``status`` is ``done`` or ``skipped``. The unique constraint makes check-in an
upsert: checking in twice on the same day updates the entry instead of
duplicating it. Entries are deleted with their habit (ON DELETE CASCADE).
"""

import uuid
from datetime import date, datetime

from sqlalchemy import DateTime, Text, UniqueConstraint
from sqlmodel import Field, SQLModel

from .users import utcnow


class HabitEntry(SQLModel, table=True):
    __tablename__ = "habit_entries"
    __table_args__ = (UniqueConstraint("habit_id", "entry_date", name="uq_habit_entries_habit_date"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    habit_id: uuid.UUID = Field(foreign_key="habits.id", index=True, ondelete="CASCADE")
    entry_date: date = Field(index=True)
    status: str = Field(max_length=10)
    note: str | None = Field(default=None, sa_type=Text)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
