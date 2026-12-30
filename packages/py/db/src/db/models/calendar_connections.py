"""CalDAV connection (phase 3a): one per owner in v1.

The Apple ID (``username``) is an identifier and stays readable; the
app-specific password is stored only as an AES-GCM token
(``password_encrypted``), never plaintext — the key lives in the
``CALDAV_CREDENTIAL_KEY`` setting / workspace secret, not in the database.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Text
from sqlmodel import Field, SQLModel

from .users import utcnow


class CalendarConnection(SQLModel, table=True):
    __tablename__ = "calendar_connections"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="users.id", index=True, unique=True)
    username: str = Field(max_length=320)
    password_encrypted: str = Field(sa_type=Text)
    calendar_url: str = Field(max_length=500)
    calendar_displayname: str = Field(default="", max_length=200)
    # Issue #7: the client's JS getTimezoneOffset() from the last manual sync.
    # Automatic (background) syncs have no browser to ask, so they reuse this
    # to map all-day plannings to the user's local day.
    utc_offset_minutes: int = Field(default=0)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
