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


# --- Issue #10: series events (one all-day recurring VEVENT per template) ---

from datetime import date

from db.models.recurrence_rules import RecurrenceRule

from api.routers.api.app.calendar._sync import build_series_vevent


def make_rule(**kwargs: object) -> RecurrenceRule:
    defaults: dict[str, object] = {
        "rrule": "FREQ=DAILY",
        "start_date": date(2026, 3, 1),
    }
    defaults.update(kwargs)
    return RecurrenceRule(**defaults)  # type: ignore[arg-type]


def test_series_event_is_all_day_with_rrule() -> None:
    ics = build_series_vevent(make_task(title="Series"), make_rule(), "uid-s1", now=NOW)
    assert ics is not None
    text = ics.decode()
    assert "DTSTART;VALUE=DATE:20260301" in text
    assert "DTEND;VALUE=DATE:20260302" in text
    assert "RRULE:FREQ=DAILY" in text
    assert "SUMMARY:Series" in text
    assert "UID:uid-s1" in text


def test_series_dtstart_is_the_first_matching_occurrence() -> None:
    # Start date is a Monday but the rule fires on Tue/Thu: RFC 5545 always
    # counts DTSTART, so DTSTART must be the app's first occurrence (Tuesday)
    # for iCloud's expansion to match the app's.
    rule = make_rule(rrule="FREQ=WEEKLY;BYDAY=TU,TH", start_date=date(2026, 3, 2))
    ics = build_series_vevent(make_task(), rule, "uid-s2", now=NOW)
    assert ics is not None
    assert "DTSTART;VALUE=DATE:20260303" in ics.decode()  # Tuesday, not Monday


def test_series_end_date_maps_to_inclusive_date_until() -> None:
    rule = make_rule(end_date=date(2026, 12, 31))
    ics = build_series_vevent(make_task(), rule, "uid-s3", now=NOW)
    assert ics is not None
    # DTSTART is a DATE, so UNTIL must be a DATE value too.
    assert "RRULE:FREQ=DAILY;UNTIL=20261231" in ics.decode()


def test_series_count_maps_to_count() -> None:
    rule = make_rule(count=5)
    ics = build_series_vevent(make_task(), rule, "uid-s4", now=NOW)
    assert ics is not None
    assert "RRULE:FREQ=DAILY;COUNT=5" in ics.decode()


def test_series_count_wins_over_end_date() -> None:
    # RFC 5545 forbids UNTIL and COUNT in one rule; the UI never sets both.
    rule = make_rule(count=5, end_date=date(2026, 12, 31))
    ics = build_series_vevent(make_task(), rule, "uid-s5", now=NOW)
    assert ics is not None
    text = ics.decode()
    assert "COUNT=5" in text
    assert "UNTIL" not in text


def test_series_without_any_occurrence_returns_none() -> None:
    # Exhausted before it starts: end date lies before the start date.
    rule = make_rule(start_date=date(2026, 3, 1), end_date=date(2026, 2, 1))
    assert build_series_vevent(make_task(), rule, "uid-s6", now=NOW) is None
    # Unparseable rule.
    bad = make_rule(rrule="FREQ=NONSENSE")
    assert build_series_vevent(make_task(), bad, "uid-s7", now=NOW) is None


def test_series_event_carries_description_and_escapes() -> None:
    task = make_task(title="Comma, title", description="Line one\nLine two")
    ics = build_series_vevent(task, make_rule(), "uid-s8", now=NOW)
    assert ics is not None
    text = ics.decode()
    assert "SUMMARY:Comma\\, title" in text
    assert "DESCRIPTION:Line one\\nLine two" in text
