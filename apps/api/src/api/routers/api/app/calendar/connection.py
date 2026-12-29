"""``/api/calendar/connection``: the CalDAV connection (phase 3a).

The Apple ID and app-specific password are entered here; the password is
stored only as an AES-GCM token (see ``_crypto``), never plaintext. The
password never leaves in a response — ``GET`` returns status metadata only.
Sync itself (pushing VEVENTs) is phase 3b.
"""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from db.accessors import calendar_connections as connection_accessors
from db.models.calendar_connections import CalendarConnection

from .._deps import CurrentUserDep, SessionDep
from ._caldav import CaldavError, discover_calendars, probe_calendar
from ._crypto import CredentialKeyMissingError, credential_key, encrypt_secret

router = APIRouter(tags=["calendar"])


class ConnectionOut(BaseModel):
    configured: bool
    username: str | None = None
    calendar_displayname: str | None = None
    calendar_url: str | None = None


class CredentialsIn(BaseModel):
    username: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=200)


class CalendarInfoOut(BaseModel):
    url: str
    displayname: str


class ConnectionIn(CredentialsIn):
    calendar_url: str = Field(min_length=1, max_length=500)
    calendar_displayname: str = Field(default="", max_length=200)


def _caldav_http_error(cause: CaldavError) -> HTTPException:
    status = 400 if cause.code == "invalid_credentials" else 502
    return HTTPException(status_code=status, detail=cause.code)


def _out(connection: CalendarConnection | None) -> ConnectionOut:
    if connection is None:
        return ConnectionOut(configured=False)
    return ConnectionOut(
        configured=True,
        username=connection.username,
        calendar_displayname=connection.calendar_displayname,
        calendar_url=connection.calendar_url,
    )


@router.get("", operation_id="get_calendar_connection", summary="CalDAV connection status")
async def get_calendar_connection(session: SessionDep, user: CurrentUserDep) -> ConnectionOut:
    return _out(await connection_accessors.get_connection(session, user.id))


@router.post("/discover", operation_id="discover_calendars", summary="List the account's calendars")
async def discover(payload: CredentialsIn, user: CurrentUserDep) -> list[CalendarInfoOut]:
    """Validate the credentials against the CalDAV server and list its calendars.

    Nothing is stored; the password is used transiently for this request only.
    """
    try:
        calendars = await discover_calendars(payload.username, payload.password)
    except CaldavError as cause:
        raise _caldav_http_error(cause) from cause
    return [CalendarInfoOut(url=c.url, displayname=c.displayname) for c in calendars]


@router.post("", operation_id="save_calendar_connection", summary="Save the CalDAV connection")
async def save_connection(
    payload: ConnectionIn, session: SessionDep, user: CurrentUserDep
) -> ConnectionOut:
    """Verify the credentials against the chosen calendar, then store the connection."""
    try:
        key = credential_key()
    except CredentialKeyMissingError as cause:
        raise HTTPException(status_code=503, detail="credential_key_missing") from cause
    try:
        await probe_calendar(payload.username, payload.password, payload.calendar_url)
    except CaldavError as cause:
        raise _caldav_http_error(cause) from cause
    connection = CalendarConnection(
        owner_id=user.id,
        username=payload.username,
        password_encrypted=encrypt_secret(payload.password, key),
        calendar_url=payload.calendar_url,
        calendar_displayname=payload.calendar_displayname,
    )
    saved = await connection_accessors.save_connection(session, connection)
    return _out(saved)


@router.delete("", operation_id="delete_calendar_connection", status_code=204, summary="Remove the CalDAV connection")
async def delete_connection(session: SessionDep, user: CurrentUserDep) -> Response:
    connection = await connection_accessors.get_connection(session, user.id)
    if connection is not None:
        await connection_accessors.delete_connection(session, connection)
    return Response(status_code=204)
