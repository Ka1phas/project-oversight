"""Calendar event tombstones (issue #9): identities of hard-deleted tasks.

When a task row is hard-deleted — the 30-day trash purge — while it still
carries a CalDAV event identity, its event would orphan in iCloud: the sync
can no longer see the task. The purge records the identity here; the next sync
deletes the event and removes the tombstone. A failed deletion keeps the
tombstone for the next run.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel

from .users import utcnow


class CalendarTombstone(SQLModel, table=True):
    __tablename__ = "calendar_tombstones"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    calendar_event_uid: str = Field(max_length=100)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
