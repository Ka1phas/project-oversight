"""RFC 5545 rule validation, shared by the task and habit routers (private module)."""

from datetime import datetime, timezone

from dateutil.rrule import rrulestr


def valid_rrule(rrule: str) -> bool:
    try:
        rrulestr(rrule, dtstart=datetime(2000, 1, 1, tzinfo=timezone.utc))
    except ValueError:
        return False
    return True
