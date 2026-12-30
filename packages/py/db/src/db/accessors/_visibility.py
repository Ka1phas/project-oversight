"""Visibility expressions for the trash (issue #13) and subtasks (issue #12).

An entity is visible when it carries no ``deleted_at`` stamp of its own AND no
ancestor is trashed: tasks hide with their project and — since issue #12 —
with their parent task (subtasks), notes with their project and/or task, links
with their project and/or task. Restoring an ancestor makes the whole package
reappear; an individually stamped child keeps its own stamp and stays hidden.

Subtasks are one level deep (enforced at the API), so the parent chain is at
most two tasks long; the expressions below unroll exactly that.

Links carry no stamp of their own — they are not individually trashable; they
hide with their parent (issue #13).
"""

from typing import Any

from sqlalchemy import and_, or_
from sqlalchemy.orm import InstrumentedAttribute, aliased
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


def _task_row_trashed(task: Any) -> Any:
    """Trash condition for one task row: own stamp or its project trashed."""
    return or_(
        task.deleted_at.is_not(None),
        and_(task.project_id.is_not(None), project_trashed(task.project_id)),
    )


def task_trashed(task_id_column: InstrumentedAttribute[Any]) -> Any:
    """EXISTS subquery: the referenced task is trashed, its project is, or its
    parent task is (subtasks hide with the parent, issue #12)."""
    parent = aliased(Task)
    parent_trashed = (
        select(parent).where(parent.id == Task.parent_id, _task_row_trashed(parent)).exists()
    )
    return (
        select(Task)
        .where(
            Task.id == task_id_column,
            or_(
                _task_row_trashed(Task),
                and_(Task.parent_id.is_not(None), parent_trashed),
            ),
        )
        .exists()
    )


def task_ancestors_ok() -> Any:
    """SQL expression: a task row's ancestors (project, parent task) are not trashed."""
    parent = aliased(Task)
    parent_ok = or_(
        Task.parent_id.is_(None),
        ~(
            select(parent)
            .where(parent.id == Task.parent_id, _task_row_trashed(parent))
            .exists()
        ),
    )
    return and_(
        or_(Task.project_id.is_(None), ~project_trashed(Task.project_id)),
        parent_ok,
    )


def project_visible() -> Any:
    """SQL expression: a project row is visible (no own stamp)."""
    return Project.deleted_at.is_(None)


def top_level_task_visible(task: Any) -> Any:
    """Visibility for a top-level task entity (own stamp + project chain).

    For aliased task entities in joins — subtasks never appear there because
    the API keeps them out of dependencies (issue #15).
    """
    return and_(
        task.deleted_at.is_(None),
        or_(task.project_id.is_(None), ~project_trashed(task.project_id)),
    )


def task_visible() -> Any:
    """SQL expression: a task row is visible (no own stamp, ancestors not trashed)."""
    return and_(Task.deleted_at.is_(None), task_ancestors_ok())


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
