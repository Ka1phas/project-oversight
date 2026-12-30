"""Visibility expressions for the trash (issue #13).

An entity is visible when it carries no ``deleted_at`` stamp of its own AND no
ancestor is trashed: tasks hide with their project, notes with their project
and/or task, links with their project and/or task. Restoring an ancestor makes
the whole package reappear; an individually stamped child keeps its own stamp
and stays hidden.

Links carry no stamp of their own — they are not individually trashable; they
hide with their parent (issue #13).
"""

from typing import Any

from sqlalchemy import and_, or_
from sqlalchemy.orm import InstrumentedAttribute
from sqlmodel import select

from db.models.links import Link
from db.models.notes import Note
from db.models.projects import Project
from db.models.tasks import Task


def project_trashed(project_id_column: InstrumentedAttribute[Any]) -> Any:
    """EXISTS subquery: the project referenced by the column is trashed."""
    return (
        select(Project)
        .where(Project.id == project_id_column, Project.deleted_at.is_not(None))
        .exists()
    )


def task_trashed(task_id_column: InstrumentedAttribute[Any]) -> Any:
    """EXISTS subquery: the referenced task is trashed or its project is."""
    return (
        select(Task)
        .where(
            Task.id == task_id_column,
            or_(
                Task.deleted_at.is_not(None),
                and_(Task.project_id.is_not(None), project_trashed(Task.project_id)),
            ),
        )
        .exists()
    )


def project_visible() -> Any:
    """SQL expression: a project row is visible (no own stamp)."""
    return Project.deleted_at.is_(None)


def task_visible() -> Any:
    """SQL expression: a task row is visible (no own stamp, project not trashed)."""
    return and_(
        Task.deleted_at.is_(None),
        or_(Task.project_id.is_(None), ~project_trashed(Task.project_id)),
    )


def note_visible() -> Any:
    """SQL expression: a note row is visible (no own stamp, parents not trashed)."""
    return and_(
        Note.deleted_at.is_(None),
        or_(Note.project_id.is_(None), ~project_trashed(Note.project_id)),
        or_(Note.task_id.is_(None), ~task_trashed(Note.task_id)),
    )


def link_visible() -> Any:
    """SQL expression: a link row is visible (parents not trashed; links carry no own stamp)."""
    return and_(
        or_(Link.project_id.is_(None), ~project_trashed(Link.project_id)),
        or_(Link.task_id.is_(None), ~task_trashed(Link.task_id)),
    )
