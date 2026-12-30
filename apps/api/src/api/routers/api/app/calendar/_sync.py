"""Phase 3b: the one-way push sync — Oversight is the master, iCloud the mirror.

Scope per the design review: open tasks with ``scheduled_at`` only; ``due_date``-only
tasks are not synced. Issue #10 added series: each visible series TEMPLATE pushes
one all-day recurring VEVENT (DTSTART;VALUE=DATE + RRULE) — instances stay out in
v1, so single-instance edits (moved/deleted occurrences) remain app-only and are
documented as known drift. All-day plannings become ``DTSTART;VALUE=DATE`` on the
user's local day (the client sends its JS ``getTimezoneOffset()``), timed plannings
become UTC ``DATE-TIME``.

Change detection: ``tasks.calendar_synced_at`` stores the task's ``updated_at``
at the last successful push — a task whose ``updated_at`` has not moved past it
is skipped as unchanged. Events of tasks that are no longer syncable (completed,
unscheduled, trashed per issue #13) are deleted and their sync identity cleared.
Externally modified or deleted events are healed on the next push (etag
conflict → unconditional re-PUT). Hard-deleted tasks (the 30-day trash purge)
leave tombstones (issue #9) whose events the sync deletes; failed deletions
keep the tombstone for retry. Only events whose identity the app recorded are
ever deleted, so foreign events on the same calendar are never touched.
"""

import uuid
from datetime import UTC, datetime, time, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from db.accessors import calendar_connections as connection_accessors
from db.accessors import calendar_tombstones as tombstone_accessors
from db.accessors import recurrence_rules as rule_accessors
from db.accessors import tasks as task_accessors
from db.accessors.tasks import next_occurrence
from db.models.recurrence_rules import RecurrenceRule
from db.models.tasks import Task
from db.models.users import User

from ._caldav import CaldavError, delete_event, get_event_etag, put_event
from ._crypto import credential_key, decrypt_secret

PRODID = "-//Oversight//Oversight 1.0//EN"

# iCloud refuses PUTs of events without DTEND (404/403 — probed by the caldav
# library's compatibility hints), so every event gets an end: timed plannings
# default to one hour unless the task carries its own duration (issue #8),
# all-day plannings run to the next day (DTEND is non-inclusive per RFC 5545).
DEFAULT_EVENT_DURATION = timedelta(hours=1)


class NoConnectionError(Exception):
    """Raised when the owner has no CalDAV connection configured."""


def escape_ical(text: str) -> str:
    """Escape a TEXT value per RFC 5545 (backslash, semicolon, comma, newline)."""
    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def build_vevent(task: Task, uid: str, utc_offset_minutes: int, *, now: datetime | None = None) -> bytes:
    """The VCALENDAR payload for one task. Lines are not folded (v1 simplification)."""
    stamp = (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    scheduled = task.scheduled_at
    if scheduled is None:
        raise ValueError("build_vevent requires a scheduled task")
    if task.scheduled_all_day:
        # All-day plannings store the user's local midnight as a UTC instant;
        # the event day is that local day, recovered via the client's offset.
        tz = timezone(timedelta(minutes=-utc_offset_minutes))
        day = scheduled.astimezone(tz).date()
        dtstart = f"DTSTART;VALUE=DATE:{day.strftime('%Y%m%d')}"
        dtend = f"DTEND;VALUE=DATE:{(day + timedelta(days=1)).strftime('%Y%m%d')}"
    else:
        start_utc = scheduled.astimezone(UTC)
        # Issue #8: the task's own duration wins; NULL keeps the one-hour default.
        duration = (
            timedelta(minutes=task.duration_minutes)
            if task.duration_minutes is not None
            else DEFAULT_EVENT_DURATION
        )
        end_utc = start_utc + duration
        dtstart = f"DTSTART:{start_utc.strftime('%Y%m%dT%H%M%SZ')}"
        dtend = f"DTEND:{end_utc.strftime('%Y%m%dT%H%M%SZ')}"
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{stamp}",
        dtstart,
        dtend,
        f"SUMMARY:{escape_ical(task.title)}",
    ]
    if task.description:
        lines.append(f"DESCRIPTION:{escape_ical(task.description)}")
    lines += ["END:VEVENT", "END:VCALENDAR", ""]
    return "\r\n".join(lines).encode("utf-8")


def build_series_vevent(
    template: Task, rule: RecurrenceRule, uid: str, *, now: datetime | None = None
) -> bytes | None:
    """The VCALENDAR payload for a series template: one all-day recurring VEVENT.

    Issue #10, per the design review: series sync as native RRULE series,
    all-day (the app's occurrences carry no time of day — they spawn at
    midnight UTC from ``rule.start_date``). Returns None when the rule yields
    no occurrence at all (unparseable, or exhausted before it starts); the
    caller then treats the template as not syncable.

    DTSTART is the app's own first occurrence (dateutil semantics), not
    ``rule.start_date``: RFC 5545 always counts DTSTART as an occurrence,
    so only this choice makes iCloud's expansion match the app's. ``end_date``
    maps to an inclusive date-form UNTIL (DTSTART is a DATE, so UNTIL must be
    too), ``count`` to COUNT. RFC forbids UNTIL and COUNT in one rule; the UI
    never sets both (API-only edge) — COUNT wins and the app stays master.
    """
    start = datetime.combine(rule.start_date, time.min, tzinfo=timezone.utc)
    first = next_occurrence(rule, start - timedelta(seconds=1))
    if first is None:
        return None
    day = first.date()
    recur = rule.rrule
    if rule.count is not None:
        recur += f";COUNT={rule.count}"
    elif rule.end_date is not None:
        recur += f";UNTIL={rule.end_date.strftime('%Y%m%d')}"
    stamp = (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{day.strftime('%Y%m%d')}",
        f"DTEND;VALUE=DATE:{(day + timedelta(days=1)).strftime('%Y%m%d')}",
        f"RRULE:{recur}",
        f"SUMMARY:{escape_ical(template.title)}",
    ]
    if template.description:
        lines.append(f"DESCRIPTION:{escape_ical(template.description)}")
    lines += ["END:VEVENT", "END:VCALENDAR", ""]
    return "\r\n".join(lines).encode("utf-8")


async def sync_calendar(
    session: AsyncSession,
    user: User,
    utc_offset_minutes: int = 0,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Push all syncable tasks to the connected calendar; returns the report."""
    connection = await connection_accessors.get_connection(session, user.id)
    if connection is None:
        raise NoConnectionError("no calendar connection configured")
    # Issue #7: remember the client's offset so automatic background syncs
    # (which have no browser to ask) map all-day plannings to the same local day.
    if connection.utc_offset_minutes != utc_offset_minutes:
        connection.utc_offset_minutes = utc_offset_minutes
        await session.commit()
    password = decrypt_secret(connection.password_encrypted, credential_key())
    username = connection.username
    calendar_url = connection.calendar_url

    report: dict[str, Any] = {
        "created": 0,
        "updated": 0,
        "unchanged": 0,
        "deleted": 0,
        "failed": 0,
        "errors": [],
    }

    def fail(task: Task, code: str) -> None:
        report["failed"] += 1
        report["errors"].append({"task_id": str(task.id), "title": task.title, "code": code})

    syncable = await task_accessors.list_syncable_tasks(session, user.id)

    # Issue #10: series templates push one recurring all-day event each.
    # Templates whose rule yields no occurrence are not syncable — their
    # events are removed by the deletion loop below. Instances stay out in
    # v1 (single-instance edits are app-only, documented drift).
    pending: list[tuple[Task, str, bytes]] = []
    for task in syncable:
        uid = task.calendar_event_uid or str(uuid.uuid4())
        pending.append((task, uid, build_vevent(task, uid, utc_offset_minutes)))
    series_ids: set[uuid.UUID] = set()
    for template in await task_accessors.list_syncable_series(session, user.id):
        rule = (
            await rule_accessors.get_rule(session, user.id, template.recurrence_rule_id)
            if template.recurrence_rule_id is not None
            else None
        )
        uid = template.calendar_event_uid or str(uuid.uuid4())
        ics = build_series_vevent(template, rule, uid) if rule is not None else None
        if ics is None:
            fail(template, "invalid_rrule")
            continue
        pending.append((template, uid, ics))
        series_ids.add(template.id)

    syncable_ids = {task.id for task in syncable} | series_ids

    for task, uid, ics in pending:
        if (
            task.calendar_event_uid is not None
            and task.calendar_synced_at is not None
            and task.calendar_synced_at == task.updated_at
        ):
            # Unchanged locally — but the app is the master: verify the event
            # still exists unmodified before skipping it.
            try:
                current_etag = await get_event_etag(
                    username, password, calendar_url, task.calendar_event_uid, transport=transport
                )
            except CaldavError as cause:
                fail(task, cause.code)
                continue
            if current_etag is not None and current_etag == task.calendar_etag:
                report["unchanged"] += 1
                continue
            # Externally changed or deleted — fall through and re-push.
        is_update = task.calendar_event_uid is not None
        try:
            etag = await put_event(
                username,
                password,
                calendar_url,
                uid,
                ics,
                etag=task.calendar_etag if is_update else None,
                transport=transport,
            )
        except CaldavError as cause:
            if cause.code != "etag_conflict":
                fail(task, cause.code)
                continue
            # Etag conflict: the event changed or vanished externally. The app is
            # the master — re-push unconditionally.
            try:
                etag = await put_event(
                    username, password, calendar_url, uid, ics, overwrite=True, transport=transport
                )
            except CaldavError as retry_cause:
                fail(task, retry_cause.code)
                continue
        task.calendar_event_uid = uid
        task.calendar_etag = etag
        task.calendar_synced_at = task.updated_at
        await task_accessors.save_sync_state(session, task)
        report["updated" if is_update else "created"] += 1

    # Events of tasks that are no longer syncable are deleted; the identity is
    # cleared so a later re-schedule starts fresh.
    for task in await task_accessors.list_synced_tasks(session, user.id):
        if task.id in syncable_ids:
            continue
        try:
            await delete_event(
                username,
                password,
                calendar_url,
                task.calendar_event_uid,  # type: ignore[arg-type]  (list_synced_tasks filters nulls)
                etag=task.calendar_etag,
                transport=transport,
            )
        except CaldavError as cause:
            fail(task, cause.code)
            continue
        task.calendar_event_uid = None
        task.calendar_etag = None
        task.calendar_synced_at = None
        await task_accessors.save_sync_state(session, task)
        report["deleted"] += 1

    # Issue #9: events of hard-deleted tasks (the trash purge) are deleted via
    # their tombstones; a failed deletion keeps the tombstone for the next run.
    for tombstone in await tombstone_accessors.list_for_owner(session, user.id):
        try:
            await delete_event(
                username,
                password,
                calendar_url,
                tombstone.calendar_event_uid,
                transport=transport,
            )
        except CaldavError as cause:
            report["failed"] += 1
            report["errors"].append(
                {"task_id": None, "title": tombstone.calendar_event_uid, "code": cause.code}
            )
            continue
        await tombstone_accessors.remove(session, tombstone)
        report["deleted"] += 1

    return report
