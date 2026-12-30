"""Projects: the thing being overseen — a home renovation, a programming project, a hobby.

Status values: ``active`` / ``on_hold`` / ``completed`` / ``archived`` (validated at the
API boundary). ``position`` orders projects in lists; it uses fractional indexing so
reordering never rewrites a whole list.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, LargeBinary, Text
from sqlmodel import Field, SQLModel

from .users import utcnow


class Project(SQLModel, table=True):
    __tablename__ = "projects"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    category_id: uuid.UUID | None = Field(default=None, foreign_key="categories.id", ondelete="SET NULL")
    name: str = Field(max_length=200)
    description: str | None = Field(default=None, sa_type=Text)
    status: str = Field(default="active", max_length=20, index=True)
    color: str | None = Field(default=None, max_length=7)
    position: float = Field(default=0.0)
    # Phase 2.5 R10: the project picture, client-side downscaled before upload.
    # Never serialized into JSON responses — only via /api/projects/{id}/image
    # and as base64 in the data export.
    image: bytes | None = Field(default=None, sa_type=LargeBinary)
    image_mime: str | None = Field(default=None, max_length=50)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    # Phase 2.6 (issue #13): trash. Set when the project is soft-deleted; the
    # whole package (tasks, notes, links) hides with it via the parent chain.
    deleted_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))

    @property
    def has_image(self) -> bool:
        """Exposed in ProjectOut so lists never carry the image bytes themselves."""
        return self.image is not None
