"""Recurrence rules for repeating tasks (phase 2).

The rule is an RFC 5545 recurrence string (``FREQ=WEEKLY;BYDAY=MO``), parsed with
python-dateutil when occurrences are computed. A task that carries a rule is the
*template* of a series: it stays in ``backlog`` and is hidden from boards by default;
the visible tasks are the generated instances (``tasks.recurrence_parent_id``).
"""

import uuid
from datetime import date, datetime

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel

from .users import utcnow


class RecurrenceRule(SQLModel, table=True):
    __tablename__ = "recurrence_rules"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    rrule: str = Field(max_length=200)
    start_date: date
    end_date: date | None = Field(default=None)
    count: int | None = Field(default=None)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
