"""``POST /api/calendar/sync``: push scheduled tasks to the connected calendar (phase 3b).

One-way, app is the master. The client sends its JS ``getTimezoneOffset()`` so
all-day plannings land on the user's local day. Errors are reported per task in
the report rather than failing the whole sync.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from .._deps import CurrentUserDep, SessionDep
from ._crypto import CredentialKeyMissingError
from ._sync import NoConnectionError
from ._sync import sync_calendar as run_sync

router = APIRouter(tags=["calendar"])


class SyncErrorOut(BaseModel):
    # None for tombstone deletions (issue #9): the task row is already gone,
    # the title carries the event uid instead.
    task_id: UUID | None = None
    title: str
    code: str


class SyncReportOut(BaseModel):
    created: int
    updated: int
    unchanged: int
    deleted: int
    failed: int
    errors: list[SyncErrorOut]


@router.post("", operation_id="sync_calendar", summary="Push scheduled tasks to the connected calendar")
async def sync_calendar(
    session: SessionDep,
    user: CurrentUserDep,
    utc_offset: Annotated[int, Query(alias="utc_offset")] = 0,
) -> SyncReportOut:
    try:
        report = await run_sync(session, user, utc_offset)
    except NoConnectionError as cause:
        raise HTTPException(status_code=400, detail="no_connection") from cause
    except CredentialKeyMissingError as cause:
        raise HTTPException(status_code=503, detail="credential_key_missing") from cause
    return SyncReportOut(**report)
