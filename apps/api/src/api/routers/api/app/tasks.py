"""``/api/tasks``: task CRUD, kanban moves, recurrence, and a task's notes."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from db.accessors import categories as category_accessors
from db.accessors import notes as note_accessors
from db.accessors import projects as project_accessors
from db.accessors import task_dependencies as dependency_accessors
from db.accessors import tasks as task_accessors
from db.models.notes import Note
from db.models.tasks import Task

from ._blocked import attach_blocked
from ._deps import CurrentUserDep, SessionDep
from ._rrule import valid_rrule

router = APIRouter(tags=["tasks"])

TaskStatus = Literal["backlog", "todo", "in_progress", "on_hold", "done"]
TaskPriority = Literal["none", "low", "medium", "high"]


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    project_id: UUID | None = None
    category_id: UUID | None = None
    description: str | None = None
    instructions: str | None = None
    status: TaskStatus = "backlog"
    priority: TaskPriority = "none"
    due_date: date | None = None
    scheduled_at: datetime | None = None
    # True when only the day was planned (no time); the client stores local midnight.
    scheduled_all_day: bool = False
    # Issue #8: optional event duration in minutes for the calendar sync;
    # NULL keeps the default (one hour timed, all-day ignores it).
    duration_minutes: int | None = Field(default=None, gt=0, le=10080)
    # Absent: appended at the bottom of the status column.
    position: float | None = None


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    project_id: UUID | None = None
    category_id: UUID | None = None
    description: str | None = None
    instructions: str | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    due_date: date | None = None
    scheduled_at: datetime | None = None
    scheduled_all_day: bool | None = None
    duration_minutes: int | None = Field(default=None, gt=0, le=10080)
    position: float | None = None


class TaskPosition(BaseModel):
    """A kanban move: the column and the fractional position within it."""

    status: TaskStatus
    position: float


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID | None
    category_id: UUID | None
    parent_id: UUID | None
    title: str
    description: str | None
    instructions: str | None
    status: TaskStatus
    priority: TaskPriority
    position: float
    due_date: date | None
    scheduled_at: datetime | None
    scheduled_all_day: bool
    duration_minutes: int | None
    # Issue #15: titles of active blockers (visible and not done) — attached
    # by the list/detail endpoints, empty for unblocked tasks.
    blocked_by: list[str] = []
    completed_at: datetime | None
    recurrence_rule_id: UUID | None
    recurrence_parent_id: UUID | None
    created_at: datetime
    updated_at: datetime


class RecurrenceIn(BaseModel):
    rrule: str = Field(min_length=1, max_length=200)
    start_date: date
    end_date: date | None = None
    count: int | None = Field(default=None, ge=1)


class SubtaskCreate(BaseModel):
    """Issue #12: a checklist item — only a title; everything else is inherited."""

    title: str = Field(min_length=1, max_length=300)


class DependencyCreate(BaseModel):
    """Issue #15: mark the task as blocked by another task."""

    blocked_by_id: UUID


class DependenciesOut(BaseModel):
    """Both directions of a task's dependency edges (visible tasks only)."""

    blocked_by: list[TaskOut]
    blocking: list[TaskOut]


class RecurrenceRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    rrule: str
    start_date: date
    end_date: date | None
    count: int | None
    created_at: datetime


class RecurrenceOut(BaseModel):
    task: TaskOut
    rule: RecurrenceRuleOut
    spawned: TaskOut | None


class CompleteOut(BaseModel):
    task: TaskOut
    spawned: TaskOut | None


class NoteCreate(BaseModel):
    body: str = Field(min_length=1)


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID | None
    task_id: UUID | None
    body: str
    created_at: datetime
    updated_at: datetime


async def _owned_task(session: SessionDep, user: CurrentUserDep, task_id: UUID) -> Task:
    task = await task_accessors.get_task(session, user.id, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task_not_found")
    return task


async def _check_references(
    session: SessionDep, user: CurrentUserDep, project_id: UUID | None, category_id: UUID | None
) -> None:
    if project_id is not None and await project_accessors.get_project(session, user.id, project_id) is None:
        raise HTTPException(status_code=400, detail="project_not_found")
    if category_id is not None and await category_accessors.get_category(session, user.id, category_id) is None:
        raise HTTPException(status_code=400, detail="category_not_found")


@router.get("", operation_id="list_tasks", summary="List tasks with filters")
async def list_tasks(
    session: SessionDep,
    user: CurrentUserDep,
    project_id: UUID | None = None,
    status: TaskStatus | None = None,
    category_id: UUID | None = None,
    priority: TaskPriority | None = None,
    due_before: date | None = None,
    due_after: date | None = None,
    include_templates: bool = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[TaskOut]:
    rows = await task_accessors.list_tasks(
        session,
        user.id,
        project_id=project_id,
        status=status,
        category_id=category_id,
        priority=priority,
        due_before=due_before,
        due_after=due_after,
        include_templates=include_templates,
        limit=limit,
        offset=offset,
    )
    outs = [TaskOut.model_validate(row) for row in rows]
    await attach_blocked(session, outs)
    return outs


@router.post("", operation_id="create_task", status_code=201, summary="Create a task")
async def create_task(payload: TaskCreate, session: SessionDep, user: CurrentUserDep) -> TaskOut:
    await _check_references(session, user, payload.project_id, payload.category_id)
    data = payload.model_dump()
    if data["position"] is None:
        data["position"] = await task_accessors.next_position(session, user.id, data["status"])
    task = Task(owner_id=user.id, **data)
    return TaskOut.model_validate(await task_accessors.insert(session, task))


@router.get("/{task_id}", operation_id="get_task", summary="Get one task")
async def get_task(task_id: UUID, session: SessionDep, user: CurrentUserDep) -> TaskOut:
    out = TaskOut.model_validate(await _owned_task(session, user, task_id))
    await attach_blocked(session, [out])
    return out


@router.get("/{task_id}/subtasks", operation_id="list_subtasks", summary="A task's subtask checklist")
async def list_subtasks(task_id: UUID, session: SessionDep, user: CurrentUserDep) -> list[TaskOut]:
    """Issue #12: the visible subtasks of a task, in checklist order."""
    await _owned_task(session, user, task_id)
    rows = await task_accessors.list_subtasks(session, user.id, task_id)
    return [TaskOut.model_validate(row) for row in rows]


@router.post(
    "/{task_id}/subtasks",
    operation_id="create_subtask",
    status_code=201,
    summary="Add a subtask (checklist item) to a task",
)
async def create_subtask(
    task_id: UUID, payload: SubtaskCreate, session: SessionDep, user: CurrentUserDep
) -> TaskOut:
    """Issue #12: one level only — a subtask cannot have subtasks itself."""
    parent = await _owned_task(session, user, task_id)
    if parent.parent_id is not None:
        raise HTTPException(status_code=400, detail="subtask_one_level")
    subtask = await task_accessors.create_subtask(session, user.id, parent, payload.title.strip())
    return TaskOut.model_validate(subtask)


@router.get(
    "/{task_id}/dependencies",
    operation_id="list_task_dependencies",
    summary="A task's dependency edges in both directions",
)
async def list_task_dependencies(
    task_id: UUID, session: SessionDep, user: CurrentUserDep
) -> DependenciesOut:
    """Issue #15: visible blockers and blocked tasks of one task."""
    await _owned_task(session, user, task_id)
    blocked_by, blocking = await dependency_accessors.list_for_task(session, task_id)
    return DependenciesOut(
        blocked_by=[TaskOut.model_validate(row) for row in blocked_by],
        blocking=[TaskOut.model_validate(row) for row in blocking],
    )


@router.post(
    "/{task_id}/dependencies",
    operation_id="add_task_dependency",
    status_code=201,
    summary="Mark a task as blocked by another task",
)
async def add_task_dependency(
    task_id: UUID, payload: DependencyCreate, session: SessionDep, user: CurrentUserDep
) -> TaskOut:
    """Issue #15: add a "blocked by" edge, with self/cycle/subtask guards."""
    task = await _owned_task(session, user, task_id)
    blocker = await _owned_task(session, user, payload.blocked_by_id)
    if task.id == blocker.id:
        raise HTTPException(status_code=400, detail="dependency_self")
    if task.parent_id is not None or blocker.parent_id is not None:
        raise HTTPException(status_code=400, detail="dependency_subtask")
    if await dependency_accessors.get_edge(session, task.id, blocker.id) is not None:
        raise HTTPException(status_code=400, detail="dependency_exists")
    if await dependency_accessors.would_create_cycle(session, task.id, blocker.id):
        raise HTTPException(status_code=400, detail="dependency_cycle")
    await dependency_accessors.add(session, task.id, blocker.id)
    out = TaskOut.model_validate(task)
    await attach_blocked(session, [out])
    return out


@router.delete(
    "/{task_id}/dependencies/{blocked_by_id}",
    operation_id="remove_task_dependency",
    status_code=204,
    summary="Remove a blocked-by edge",
)
async def remove_task_dependency(
    task_id: UUID, blocked_by_id: UUID, session: SessionDep, user: CurrentUserDep
) -> Response:
    """Issue #15: remove one edge; 404 when it does not exist."""
    await _owned_task(session, user, task_id)
    removed = await dependency_accessors.remove(session, task_id, blocked_by_id)
    if not removed:
        raise HTTPException(status_code=404, detail="dependency_not_found")
    return Response(status_code=204)


@router.patch("/{task_id}", operation_id="update_task", summary="Update a task")
async def update_task(task_id: UUID, payload: TaskPatch, session: SessionDep, user: CurrentUserDep) -> TaskOut:
    task = await _owned_task(session, user, task_id)
    await _check_references(session, user, payload.project_id, payload.category_id)
    changes = payload.model_dump(exclude_unset=True)
    # Issue #12: subtasks are pure checklist items — no own planning.
    if task.parent_id is not None and {
        "scheduled_at",
        "scheduled_all_day",
        "due_date",
        "duration_minutes",
    } & changes.keys():
        raise HTTPException(status_code=400, detail="subtask_no_planning")
    new_status = changes.pop("status", None)
    for key, value in changes.items():
        setattr(task, key, value)
    if new_status == "done" and task.status != "done":
        # Any path that marks a task done spawns the next series instance.
        task, _spawned = await task_accessors.complete_task(session, user.id, task)
        return TaskOut.model_validate(task)
    if new_status is not None:
        task.status = new_status
    return TaskOut.model_validate(await task_accessors.save(session, task))


@router.patch("/{task_id}/position", operation_id="move_task", summary="Move a task on the kanban board")
async def move_task(task_id: UUID, payload: TaskPosition, session: SessionDep, user: CurrentUserDep) -> TaskOut:
    task = await _owned_task(session, user, task_id)
    if payload.status == "done" and task.status != "done":
        # Dropping into the done column completes the task and spawns the next instance.
        task, _spawned = await task_accessors.complete_task(session, user.id, task)
        task.position = payload.position
        return TaskOut.model_validate(await task_accessors.save(session, task))
    task.status = payload.status
    task.position = payload.position
    return TaskOut.model_validate(await task_accessors.save(session, task))


@router.delete("/{task_id}", operation_id="delete_task", status_code=204, summary="Move a task to the trash")
async def delete_task(task_id: UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    # Soft delete (issue #13): the task is stamped and hides; its notes and links
    # hide with it via the parent chain. The sync treats it as deleted and removes
    # its calendar event on the next run. Restore brings everything back.
    await task_accessors.delete(session, await _owned_task(session, user, task_id))
    return Response(status_code=204)


@router.get("/{task_id}/notes", operation_id="list_task_notes", summary="A task's progress notes")
async def list_task_notes(task_id: UUID, session: SessionDep, user: CurrentUserDep) -> list[NoteOut]:
    await _owned_task(session, user, task_id)
    rows = await note_accessors.list_notes(session, user.id, task_id=task_id)
    return [NoteOut.model_validate(row) for row in rows]


@router.post("/{task_id}/notes", operation_id="create_task_note", status_code=201, summary="Comment on progress")
async def create_task_note(
    task_id: UUID, payload: NoteCreate, session: SessionDep, user: CurrentUserDep
) -> NoteOut:
    await _owned_task(session, user, task_id)
    note = Note(owner_id=user.id, task_id=task_id, body=payload.body)
    return NoteOut.model_validate(await note_accessors.insert(session, note))


@router.post("/{task_id}/complete", operation_id="complete_task", summary="Complete a task; spawns the next series instance")
async def complete_task(task_id: UUID, session: SessionDep, user: CurrentUserDep) -> CompleteOut:
    task = await _owned_task(session, user, task_id)
    completed, spawned = await task_accessors.complete_task(session, user.id, task)
    return CompleteOut(
        task=TaskOut.model_validate(completed),
        spawned=TaskOut.model_validate(spawned) if spawned is not None else None,
    )


@router.put("/{task_id}/recurrence", operation_id="set_task_recurrence", summary="Make a task a repeating series")
async def set_task_recurrence(
    task_id: UUID, payload: RecurrenceIn, session: SessionDep, user: CurrentUserDep
) -> RecurrenceOut:
    if not valid_rrule(payload.rrule):
        raise HTTPException(status_code=400, detail="invalid_rrule")
    task = await _owned_task(session, user, task_id)
    # Issue #12: subtasks are checklist items, never series templates.
    if task.parent_id is not None:
        raise HTTPException(status_code=400, detail="subtask_no_recurrence")
    template, rule, spawned = await task_accessors.set_recurrence(
        session,
        user.id,
        task,
        rrule=payload.rrule,
        start_date=payload.start_date,
        end_date=payload.end_date,
        count=payload.count,
    )
    return RecurrenceOut(
        task=TaskOut.model_validate(template),
        rule=RecurrenceRuleOut.model_validate(rule),
        spawned=TaskOut.model_validate(spawned) if spawned is not None else None,
    )


@router.delete("/{task_id}/recurrence", operation_id="clear_task_recurrence", status_code=204, summary="Stop a series; instances become one-off tasks")
async def clear_task_recurrence(task_id: UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    task = await _owned_task(session, user, task_id)
    if task.recurrence_rule_id is None:
        raise HTTPException(status_code=400, detail="no_recurrence")
    await task_accessors.clear_recurrence(session, user.id, task)
    return Response(status_code=204)
