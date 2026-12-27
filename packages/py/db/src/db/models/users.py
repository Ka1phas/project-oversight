"""The app's users.

Phase 1 serves a single person: the migration seeds one default user (``DEFAULT_USER_ID``)
and every query scopes to it through the API's ``current_user`` dependency. Phase 4
replaces that dependency with the gateway identity and populates ``email``; the table
itself needs no change then, which is the multi-user-ready bet this schema makes.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel

# The seeded phase-1 user. A fixed id keeps tests and the migration deterministic; the
# migration hardcodes the same literal (migrations must not import app code).
DEFAULT_USER_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    email: str | None = Field(default=None, max_length=320)
    display_name: str = Field(max_length=200)
    # The UI locale, "en" (default) or "de"; the web app also keeps its own cookie copy.
    locale: str = Field(default="en", max_length=8)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
