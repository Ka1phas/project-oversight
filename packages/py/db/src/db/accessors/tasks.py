"""Task table access: the only place tasks are read or written.

Phase 2 recurrence: a task with ``recurrence_rule_id`` is a series template
(hidden from lists unless ``include_templates``); instances carry
``recurrence_parent_id``. Completing an instance spawns the next occurrence
computed from the template's RFC 5545 rule via python-dateutil.
"""

from collections.abc import Sequence
from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID

from dateutil.rrule import rrulestr
from sqlalchemy import and_, func, or_, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from db.accessors import recurrence_rules as rule_accessors
from db.accessors._ilike import ilike_pattern
from db.accessors._visibility import task_visible
from db.models.recurrence_rules import RecurrenceRule
from db.models.tasks import Task
from db.models.users import utcnow


async def list_tasks(
    session: AsyncSession,
    owner_id: UUID,
    *,
    project_id: UUID | None = None,
    status: str | None = None,
    category_id: UUID | None = None,
    priority: str | None = None,
    due_before: date | None = None,
    due_after: date | None = None,
    include_templates: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[Task]:
    # Issue #12: subtasks live only inside their parent's detail view.
    stmt = select(Task).where(Task.owner_id == owner_id, task_visible(), Task.parent_id.is_(None))
    if not include_templates:
        # Series templates stay out of boards and lists; instances are ordinary tasks.
        stmt = stmt.where(Task.recurrence_rule_id.is_(None))
    if project_id is not None:
        stmt = stmt.where(Task.project_id == project_id)
    if status is not None:
        stmt = stmt.where(Task.status == status)
    if category_id is not None:
        stmt = stmt.where(Task.category_id == category_id)
    if priority is not None:
        stmt = stmt.where(Task.priority == priority)
    if due_before is not None:
        stmt = stmt.where(Task.due_date <= due_before)
    if due_after is not None:
        stmt = stmt.where(Task.due_date >= due_after)
    stmt = stmt.order_by(Task.status, Task.position, Task.created_at).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return result.scalars().all()


async def search_tasks(
    session: AsyncSession, owner_id: UUID, query: str, *, limit: int = 20
) -> Sequence[Task]:
    """Non-template tasks whose title or description contains ``query`` (case-insensitive).

    Series templates stay hidden, like in every list; their instances carry the
    same title and are found instead.
    """
    pattern = ilike_pattern(query)
    stmt = (
        select(Task)
        .where(
            Task.owner_id == owner_id,
            task_visible(),
            Task.parent_id.is_(None),
            Task.recurrence_rule_id.is_(None),
            or_(
                Task.title.ilike(pattern, escape="\\"),
                Task.description.ilike(pattern, escape="\\"),
            ),
        )
        .order_by(Task.created_at)
        .limit(limit)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def list_calendar_tasks(
    session: AsyncSession,
    owner_id: UUID,
    *,
    from_date: date,
    to_date: date,
    utc_offset_minutes: int = 0,
) -> Sequence[Task]:
    """Tasks touching the inclusive date range, by scheduled moment or due date.

    The scheduled window is computed in the user's timezone (JS getTimezoneOffset
    convention) so evening and all-day plannings land on their local day.
    """
    tz = timezone(timedelta(minutes=-utc_offset_minutes))
    start = datetime.combine(from_date, time.min, tzinfo=tz).astimezone(timezone.utc)
    end = datetime.combine(to_date + timedelta(days=1), time.min, tzinfo=tz).astimezone(timezone.utc)
    stmt = (
        select(Task)
        .where(Task.owner_id == owner_id, task_visible(), Task.parent_id.is_(None))
        .where(
            (Task.scheduled_at >= start)
            & (Task.scheduled_at < end)
            | (Task.due_date >= from_date)
            & (Task.due_date <= to_date)
        )
        .order_by(Task.scheduled_at, Task.due_date, Task.created_at)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def next_position(session: AsyncSession, owner_id: UUID, status: str) -> float:
    """The position appending a new task at the bottom of its kanban column."""
    result = await session.execute(
        select(func.coalesce(func.max(Task.position), 0.0)).where(
            Task.owner_id == owner_id, Task.status == status
        )
    )
    return float(result.one()[0]) + 1.0


async def list_all_tasks(session: AsyncSession, owner_id: UUID) -> Sequence[Task]:
    """Every task incl. series templates and trashed, unpaginated — for the data export."""
    result = await session.execute(
        select(Task).where(Task.owner_id == owner_id).order_by(Task.created_at)
    )
    return result.scalars().all()


async def list_syncable_tasks(session: AsyncSession, owner_id: UUID) -> Sequence[Task]:
    """Tasks the phase-3b push sync sends to CalDAV: open, scheduled, no series.

    Series are excluded in v1 per the design review — both templates
    (``recurrence_rule_id``) and their instances (``recurrence_parent_id``).
    Trashed tasks (own stamp or trashed project) are excluded too: the sync
    treats the trash as deleted and removes their events (issue #13).
    """
    stmt = (
        select(Task)
        .where(
            Task.owner_id == owner_id,
            task_visible(),
            Task.parent_id.is_(None),
            Task.status != "done",
            Task.scheduled_at.is_not(None),
            Task.recurrence_rule_id.is_(None),
            Task.recurrence_parent_id.is_(None),
        )
        .order_by(Task.created_at)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def list_syncable_series(session: AsyncSession, owner_id: UUID) -> Sequence[Task]:
    """Series templates the sync pushes as one recurring all-day event each (issue #10).

    Only the template carries the series event; instances are deliberately
    excluded in v1 — single-instance edits (moved/deleted occurrences) stay in
    the app and are documented as known drift. Templates need no
    ``scheduled_at``: the event's DTSTART comes from the rule's first
    occurrence, not from the template's own planning.
    """
    stmt = (
        select(Task)
        .where(
            Task.owner_id == owner_id,
            task_visible(),
            Task.parent_id.is_(None),
            Task.status != "done",
            Task.recurrence_rule_id.is_not(None),
        )
        .order_by(Task.created_at)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def list_synced_tasks(session: AsyncSession, owner_id: UUID) -> Sequence[Task]:
    """Tasks carrying a CalDAV event identity — candidates for event deletion.

    Deliberately UNFILTERED by trash visibility: trashed tasks must show up here
    so the sync deletes their events (issue #13).
    """
    stmt = (
        select(Task)
        .where(Task.owner_id == owner_id, Task.calendar_event_uid.is_not(None))
        .order_by(Task.created_at)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def save_sync_state(session: AsyncSession, task: Task) -> Task:
    """Persist the calendar_* columns WITHOUT touching ``updated_at``.

    ``calendar_synced_at`` stores the task's ``updated_at`` at push time; bumping
    ``updated_at`` here would make every task look dirty on the next sync.
    """
    await session.commit()
    await session.refresh(task)
    return task


async def get_task(session: AsyncSession, owner_id: UUID, task_id: UUID) -> Task | None:
    result = await session.execute(
        select(Task).where(Task.id == task_id, Task.owner_id == owner_id, task_visible())
    )
    return result.scalars().first()


async def list_subtasks(session: AsyncSession, owner_id: UUID, parent_id: UUID) -> Sequence[Task]:
    """The visible subtasks of a parent, in checklist order (issue #12)."""
    result = await session.execute(
        select(Task)
        .where(Task.owner_id == owner_id, Task.parent_id == parent_id, task_visible())
        .order_by(Task.position, Task.created_at)
    )
    return result.scalars().all()


async def create_subtask(session: AsyncSession, owner_id: UUID, parent: Task, title: str) -> Task:
    """Create a subtask inheriting project/category from the parent (issue #12).

    Subtasks are plain checklist items: status ``todo``, no planning fields,
    appended at the bottom of the sibling order.
    """
    result = await session.execute(
        select(func.coalesce(func.max(Task.position), 0.0)).where(
            Task.owner_id == owner_id, Task.parent_id == parent.id
        )
    )
    subtask = Task(
        owner_id=owner_id,
        parent_id=parent.id,
        project_id=parent.project_id,
        category_id=parent.category_id,
        title=title,
        status="todo",
        position=float(result.one()[0]) + 1.0,
    )
    return await insert(session, subtask)


async def insert(session: AsyncSession, task: Task) -> Task:
    session.add(task)
    await session.commit()
    await session.refresh(task)
    return task


async def save(session: AsyncSession, task: Task) -> Task:
    task.updated_at = utcnow()
    if task.status == "done" and task.completed_at is None:
        task.completed_at = utcnow()
    elif task.status != "done":
        task.completed_at = None
    await session.commit()
    await session.refresh(task)
    return task


async def delete(session: AsyncSession, task: Task) -> None:
    """Soft-delete (issue #13): stamp ``deleted_at``; ``updated_at`` stays untouched.
    The 30-day purge hard-deletes; the sync removes the calendar event meanwhile."""
    task.deleted_at = utcnow()
    await session.commit()


async def restore(session: AsyncSession, task: Task) -> None:
    """Clear the trash stamp; the task reappears (if its project is not trashed)."""
    task.deleted_at = None
    await session.commit()


def next_occurrence(rule: RecurrenceRule, after: datetime) -> datetime | None:
    """The first occurrence strictly after ``after``, honoring end_date and count.

    Returns None when the series is exhausted or the rule does not parse.
    """
    start = datetime.combine(rule.start_date, time.min, tzinfo=timezone.utc)
    try:
        occurrences = rrulestr(rule.rrule, dtstart=start)
    except ValueError:
        return None
    seen = 0
    for occurrence in occurrences:
        if rule.end_date is not None and occurrence.date() > rule.end_date:
            return None
        if occurrence <= after:
            seen += 1
            if rule.count is not None and seen >= rule.count:
                return None
            continue
        if rule.count is not None and seen + 1 > rule.count:
            return None
        return occurrence
    return None


async def _spawn_instance(
    session: AsyncSession,
    owner_id: UUID,
    template: Task,
    rule: RecurrenceRule,
    after: datetime,
) -> Task | None:
    """Create the next visible instance of a series; None when the series is over."""
    occurrence = next_occurrence(rule, after)
    if occurrence is None:
        return None
    instance = Task(
        owner_id=owner_id,
        project_id=template.project_id,
        category_id=template.category_id,
        title=template.title,
        description=template.description,
        instructions=template.instructions,
        status="todo",
        priority=template.priority,
        position=await next_position(session, owner_id, "todo"),
        scheduled_at=occurrence,
        scheduled_all_day=template.scheduled_all_day,
        duration_minutes=template.duration_minutes,
        recurrence_parent_id=template.id,
    )
    return await insert(session, instance)


async def _instance_count(session: AsyncSession, template_id: UUID) -> int:
    result = await session.execute(
        select(func.count()).select_from(Task).where(Task.recurrence_parent_id == template_id)
    )
    return int(result.one()[0])


async def set_recurrence(
    session: AsyncSession,
    owner_id: UUID,
    task: Task,
    *,
    rrule: str,
    start_date: date,
    end_date: date | None,
    count: int | None,
) -> tuple[Task, RecurrenceRule, Task | None]:
    """Attach a rule to a task (making it a series template) and spawn the first instance.

    Re-setting recurrence on an existing template updates the rule in place; the
    first instance is only spawned when the series has none yet.
    """
    if task.recurrence_rule_id is not None:
        rule = await rule_accessors.get_rule(session, owner_id, task.recurrence_rule_id)
        if rule is None:
            rule = RecurrenceRule(owner_id=owner_id, rrule=rrule, start_date=start_date)
            rule = await rule_accessors.insert(session, rule)
        else:
            rule.rrule = rrule
            rule.start_date = start_date
            rule.end_date = end_date
            rule.count = count
            rule = await rule_accessors.save(session, rule)
    else:
        rule = RecurrenceRule(
            owner_id=owner_id, rrule=rrule, start_date=start_date, end_date=end_date, count=count
        )
        rule = await rule_accessors.insert(session, rule)

    task.recurrence_rule_id = rule.id
    task.status = "backlog"  # the template's parking column per the design
    task = await save(session, task)

    spawned = None
    if await _instance_count(session, task.id) == 0:
        first_after = datetime.combine(start_date, time.min, tzinfo=timezone.utc) - timedelta(seconds=1)
        spawned = await _spawn_instance(session, owner_id, task, rule, first_after)
    return task, rule, spawned


async def clear_recurrence(session: AsyncSession, owner_id: UUID, task: Task) -> Task:
    """Detach the rule; existing instances become one-off tasks."""
    rule_id = task.recurrence_rule_id
    task.recurrence_rule_id = None
    task = await save(session, task)
    if rule_id is not None:
        rule = await rule_accessors.get_rule(session, owner_id, rule_id)
        if rule is not None:
            await rule_accessors.delete(session, rule)
    await session.execute(
        update(Task).where(Task.recurrence_parent_id == task.id).values(recurrence_parent_id=None)
    )
    await session.commit()
    return task


async def complete_task(
    session: AsyncSession, owner_id: UUID, task: Task
) -> tuple[Task, Task | None]:
    """Mark a task done; for a series instance, spawn the next occurrence.

    Returns the completed task and the spawned instance (None for one-off tasks
    or when the series is exhausted).
    """
    task.status = "done"
    task.completed_at = utcnow()
    task = await save(session, task)

    spawned = None
    if task.recurrence_parent_id is not None:
        template = await get_task(session, owner_id, task.recurrence_parent_id)
        if template is not None and template.recurrence_rule_id is not None:
            rule = await rule_accessors.get_rule(session, owner_id, template.recurrence_rule_id)
            if rule is not None:
                if task.scheduled_at is not None:
                    after = task.scheduled_at
                elif task.due_date is not None:
                    after = datetime.combine(task.due_date, time.min, tzinfo=timezone.utc)
                else:
                    after = utcnow()
                spawned = await _spawn_instance(session, owner_id, template, rule, after)
    return task, spawned


async def list_today(
    session: AsyncSession, owner_id: UUID, on_date: date, utc_offset_minutes: int
) -> dict[str, Sequence[Task]]:
    """Open, non-template tasks for the "today" view, partitioned per category.

    ``utc_offset_minutes`` is the client's JS ``getTimezoneOffset()`` (minutes
    west of UTC, e.g. -60 for Berlin winter), so "today" is the user's local
    day, not the server's. Each task appears in at most one group, in the order
    overdue → scheduled today → due today.
    """
    tz = timezone(timedelta(minutes=-utc_offset_minutes))
    local_start = datetime.combine(on_date, time.min, tzinfo=tz)
    # Generous UTC window around the local day so the SQL prefilter never drops
    # a task whose local day is on_date; the exact check happens in Python.
    window_start = local_start.astimezone(timezone.utc) - timedelta(days=1)
    window_end = (local_start + timedelta(days=1)).astimezone(timezone.utc) + timedelta(days=1)
    stmt = (
        select(Task)
        .where(
            Task.owner_id == owner_id,
            task_visible(),
            Task.parent_id.is_(None),
            Task.recurrence_rule_id.is_(None),
            Task.status != "done",
            or_(
                Task.due_date <= on_date,
                and_(Task.scheduled_at >= window_start, Task.scheduled_at <= window_end),
            ),
        )
        .order_by(Task.due_date, Task.scheduled_at, Task.created_at)
    )
    rows = (await session.execute(stmt)).scalars().all()

    overdue: list[Task] = []
    scheduled_today: list[Task] = []
    due_today: list[Task] = []
    for task in rows:
        if task.due_date is not None and task.due_date < on_date:
            overdue.append(task)
        elif task.scheduled_at is not None and task.scheduled_at.astimezone(tz).date() == on_date:
            scheduled_today.append(task)
        elif task.due_date == on_date:
            due_today.append(task)
    return {"overdue": overdue, "scheduled_today": scheduled_today, "due_today": due_today}
