"""Tasks: the todos inside (or outside) a project.

Status values are the kanban columns: ``backlog`` / ``todo`` / ``in_progress`` /
``on_hold`` / ``done``. ``position`` orders tasks within a status column and uses
fractional indexing, so a drag-and-drop move rewrites one row. ``project_id`` is
nullable: standalone todos exist outside any project.

Phase 2 added the recurrence columns: a task with ``recurrence_rule_id`` is the
template of a repeating series (hidden from boards by default); generated
instances carry ``recurrence_parent_id`` pointing at the template. Phase 3 added
the ``calendar_event_*`` sync columns: the CalDAV event identity (``uid``/``etag``)
and ``calendar_synced_at``, the ``updated_at`` value at the last successful push
— sync skips tasks whose ``updated_at`` has not moved past it.

Issue #12 added ``parent_id``: a task with a parent is a subtask — a checklist
item that lives only inside its parent's detail view (one level, no own
planning, hidden from every list, board, today, calendar and the sync).
"""

import uuid
from datetime import date, datetime

from sqlalchemy import DateTime, Text
from sqlmodel import Field, SQLModel

from .users import utcnow


class Task(SQLModel, table=True):
    __tablename__ = "tasks"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    project_id: uuid.UUID | None = Field(default=None, foreign_key="projects.id", index=True, ondelete="SET NULL")
    category_id: uuid.UUID | None = Field(default=None, foreign_key="categories.id", ondelete="SET NULL")
    title: str = Field(max_length=300)
    # What it is; instructions (below) is how to do it.
    description: str | None = Field(default=None, sa_type=Text)
    instructions: str | None = Field(default=None, sa_type=Text)
    status: str = Field(default="backlog", max_length=20, index=True)
    priority: str = Field(default="none", max_length=10)
    position: float = Field(default=0.0)
    due_date: date | None = Field(default=None)
    # The planned moment; feeds the calendar view and the phase-3 CalDAV sync.
    # All-day plannings store the user's local midnight and set the flag, so
    # "March 15" never reads as "March 15, 00:00".
    scheduled_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    scheduled_all_day: bool = Field(default=False)
    # Issue #8: optional event duration in minutes for the calendar sync.
    # NULL means the default (one hour timed; all-day plannings always run to
    # the next day and ignore this field).
    duration_minutes: int | None = Field(default=None)
    completed_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    # Phase 2: recurrence. Template tasks carry a rule; instances point at their template.
    recurrence_rule_id: uuid.UUID | None = Field(default=None, foreign_key="recurrence_rules.id", ondelete="SET NULL")
    recurrence_parent_id: uuid.UUID | None = Field(default=None, foreign_key="tasks.id", ondelete="SET NULL")
    # Issue #12: subtasks. One level only (enforced at the API); the parent
    # hard-delete cascades in the DB, and the trash purge removes the package
    # explicitly. Subtasks hide with their parent via the visibility chain.
    parent_id: uuid.UUID | None = Field(default=None, foreign_key="tasks.id", ondelete="CASCADE", index=True)
    # Phase 3b: CalDAV sync identity. Never set for series (templates/instances
    # are excluded from sync in v1). calendar_synced_at holds the updated_at
    # value at the last successful push — NOT a sync timestamp — so editing the
    # task (which bumps updated_at) marks it dirty for the next sync.
    calendar_event_uid: str | None = Field(default=None, max_length=100)
    calendar_etag: str | None = Field(default=None, max_length=200)
    calendar_synced_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    # Phase 2.6 (issue #13): trash. Set when the task is soft-deleted; tasks of
    # a trashed project hide via the parent chain without their own stamp.
    deleted_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
