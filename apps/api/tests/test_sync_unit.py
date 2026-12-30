"""Unit tests for the phase-3b sync helpers: VEVENT building and iCal escaping.

No database and no network — tasks are in-memory model instances.
"""

from datetime import UTC, datetime

from db.models.tasks import Task

from api.routers.api.app.calendar._sync import build_vevent, escape_ical

NOW = datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)


def make_task(**kwargs: object) -> Task:
    defaults: dict[str, object] = {
        "title": "Timed task",
        "scheduled_at": datetime(2026, 3, 15, 14, 30, 0, tzinfo=UTC),
        "scheduled_all_day": False,
    }
    defaults.update(kwargs)
    return Task(**defaults)  # type: ignore[arg-type]


def test_timed_event_uses_utc_date_time() -> None:
    ics = build_vevent(make_task(), "uid-1", 0, now=NOW).decode()
    assert "DTSTART:20260315T143000Z" in ics
    # iCloud refuses events without DTEND (404 on PUT) — timed plannings
    # default to a one-hour duration.
    assert "DTEND:20260315T153000Z" in ics
    assert "DTSTAMP:20260301T120000Z" in ics
    assert "UID:uid-1" in ics
    assert "SUMMARY:Timed task" in ics
    assert "BEGIN:VEVENT" in ics and "END:VCALENDAR" in ics


def test_timed_event_uses_the_task_duration_when_set() -> None:
    # Issue #8: an own duration wins over the one-hour default.
    ics = build_vevent(make_task(duration_minutes=90), "uid-7", 0, now=NOW).decode()
    assert "DTSTART:20260315T143000Z" in ics
    assert "DTEND:20260315T160000Z" in ics


def test_all_day_event_ignores_the_duration() -> None:
    # All-day plannings always run to the next day, whatever the duration says.
    task = make_task(
        scheduled_at=datetime(2026, 3, 14, 23, 0, 0, tzinfo=UTC),
        scheduled_all_day=True,
        duration_minutes=90,
    )
    ics = build_vevent(task, "uid-8", -60, now=NOW).decode()
    assert "DTSTART;VALUE=DATE:20260315" in ics
    assert "DTEND;VALUE=DATE:20260316" in ics


def test_all_day_event_uses_the_local_day_berlin() -> None:
    # Berlin winter (UTC+1, JS getTimezoneOffset = -60): local midnight of
    # March 15 is 2026-03-14T23:00Z — the event day must be March 15.
    task = make_task(
        scheduled_at=datetime(2026, 3, 14, 23, 0, 0, tzinfo=UTC), scheduled_all_day=True
    )
    ics = build_vevent(task, "uid-2", -60, now=NOW).decode()
    assert "DTSTART;VALUE=DATE:20260315" in ics
    # All-day DTEND is non-inclusive (RFC 5545): the day after.
    assert "DTEND;VALUE=DATE:20260316" in ics


def test_all_day_event_uses_the_local_day_new_york() -> None:
    # New York winter (UTC-5, JS getTimezoneOffset = 300): local midnight of
    # March 15 is 2026-03-15T05:00Z.
    task = make_task(
        scheduled_at=datetime(2026, 3, 15, 5, 0, 0, tzinfo=UTC), scheduled_all_day=True
    )
    ics = build_vevent(task, "uid-3", 300, now=NOW).decode()
    assert "DTSTART;VALUE=DATE:20260315" in ics
    assert "DTEND;VALUE=DATE:20260316" in ics


def test_description_is_included_when_present() -> None:
    ics = build_vevent(make_task(description="Bring tools"), "uid-4", 0, now=NOW).decode()
    assert "DESCRIPTION:Bring tools" in ics
    without = build_vevent(make_task(description=None), "uid-5", 0, now=NOW).decode()
    assert "DESCRIPTION" not in without


def test_ical_escaping() -> None:
    assert escape_ical("a,b;c\\d\ne") == "a\\,b\\;c\\\\d\\ne"
    task = make_task(title="Comma, semicolon; slash\\ and\nnewline")
    ics = build_vevent(task, "uid-6", 0, now=NOW).decode()
    assert "SUMMARY:Comma\\, semicolon\\; slash\\\\ and\\nnewline" in ics
