"""Categories: user-defined labels that classify projects and tasks.

A task's category overrides its project's; both are optional. Status-like values are
plain strings validated at the API boundary (Literal types), not Postgres enums, so a
future phase can add a value with a data migration instead of an ALTER TYPE.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, UniqueConstraint
from sqlmodel import Field, SQLModel

from .users import utcnow


class Category(SQLModel, table=True):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("owner_id", "name", name="uq_categories_owner_name"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    name: str = Field(max_length=100)
    # Hex color for UI chips, e.g. "#4f46e5".
    color: str = Field(default="#6b7280", max_length=7)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
