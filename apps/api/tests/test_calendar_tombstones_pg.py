"""Issues #7/#8/#9 against a live Postgres: tombstones, automatic sync, duration.

Covers the tombstone lifecycle (purge records → sync deletes the event →
tombstone removed), the retry path (failed deletion keeps the tombstone), the
utc_offset persistence on the connection, the background run_once passing
the stored offset, and the task duration (issue #8) flowing from the API
into the synced VEVENT. Same gate and scratch-database pattern as
``test_app_pg.py`` (RUN_PG_CONTRACT); reuses the fake CalDAV server from
``test_calendar_sync_pg.py``.
"""

import asyncio
import os
from datetime import timedelta
from typing import Any

import httpx
import pytest

from test_app_pg import _client_app, _dispose, scratch_url  # noqa: F401  (fixture re-export)
from test_calendar_sync_pg import (
    CALENDAR_URL,
    TEST_KEY_BYTES,
    FakeCalDAV,
    sync_calendar_session,
)

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")


def _prepare(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Patch the credential key and return the sync module + connection inserter."""
    from api.routers.api.app.calendar import _sync as sync_module
    from api.routers.api.app.calendar._crypto import encrypt_secret
    from db import get_session_maker
    from db.accessors import calendar_connections as connection_accessors
    from db.models.calendar_connections import CalendarConnection
    from db.models.users import DEFAULT_USER_ID

    monkeypatch.setattr(sync_module, "credential_key", lambda: TEST_KEY_BYTES)

    async def insert_connection(utc_offset_minutes: int = 0) -> None:
        async with get_session_maker()() as session:
            await connection_accessors.save_connection(
                session,
                CalendarConnection(
                    owner_id=DEFAULT_USER_ID,
                    username="user@example.com",
                    password_encrypted=encrypt_secret("pw", TEST_KEY_BYTES),
                    calendar_url=CALENDAR_URL,
                    calendar_displayname="Arbeit",
                    utc_offset_minutes=utc_offset_minutes,
                ),
            )

    return sync_module, insert_connection


def test_tombstone_lifecycle(scratch_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario() -> None:
        from db import get_session_maker
        from db.accessors import calendar_tombstones as tombstone_accessors
        from db.accessors import tasks as task_accessors
        from db.models.users import DEFAULT_USER_ID
        from sqlalchemy import update
        from db.models.tasks import Task
        from db.models.users import utcnow

        sync_module, insert_connection = _prepare(monkeypatch)
        from api.routers.api.app.calendar._sync import sync_calendar

        await insert_connection()
        fake = FakeCalDAV()
        transport = fake.transport()

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                task = (
                    await client.post(
                        "/api/tasks",
                        json={"title": "Doomed", "status": "todo", "scheduled_at": "2026-03-15T14:30:00Z"},
                    )
                ).json()

                # Sync 1 creates the event and stores the identity on the task.
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=0)
                assert report["created"] == 1, report
                async with get_session_maker()() as session:
                    row = await task_accessors.get_task(session, DEFAULT_USER_ID, task["id"])
                    assert row is not None and row.calendar_event_uid is not None
                    uid = row.calendar_event_uid
                assert len(fake.events) == 1

                # Trash the task and age the stamp past the retention, then
                # purge via the trash list: the row is hard-deleted and a
                # tombstone records the event identity.
                await client.delete(f"/api/tasks/{task['id']}")
                async with get_session_maker()() as session:
                    await session.execute(
                        update(Task)
                        .where(Task.id == task["id"])
                        .values(deleted_at=utcnow() - timedelta(days=31))
                    )
                    await session.commit()
                response = await client.get("/api/trash")
                assert response.status_code == 200
                async with get_session_maker()() as session:
                    assert await task_accessors.get_task(session, DEFAULT_USER_ID, task["id"]) is None
                    tombstones = await tombstone_accessors.list_for_owner(session, DEFAULT_USER_ID)
                    assert [t.calendar_event_uid for t in tombstones] == [uid]
                assert len(fake.events) == 1  # the event is still there

                # Sync 2 deletes the event via the tombstone and removes it.
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=0)
                assert report["deleted"] == 1, report
                assert report["failed"] == 0, report
                assert len(fake.events) == 0
                async with get_session_maker()() as session:
                    assert await tombstone_accessors.list_for_owner(session, DEFAULT_USER_ID) == []
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_failed_tombstone_deletion_keeps_the_tombstone(
    scratch_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def scenario() -> None:
        from db import get_session_maker
        from db.accessors import calendar_tombstones as tombstone_accessors
        from db.models.calendar_tombstones import CalendarTombstone
        from db.models.users import DEFAULT_USER_ID

        sync_module, insert_connection = _prepare(monkeypatch)
        from api.routers.api.app.calendar._sync import sync_calendar

        await insert_connection()

        # A server that refuses every DELETE.
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(500)

        transport = httpx.MockTransport(handler)

        try:
            async with get_session_maker()() as session:
                session.add(
                    CalendarTombstone(owner_id=DEFAULT_USER_ID, calendar_event_uid="uid-gone")
                )
                await session.commit()

            report = await sync_calendar_session(sync_calendar, transport, utc_offset=0)
            assert report["failed"] == 1, report
            assert report["errors"][0]["task_id"] is None
            assert report["errors"][0]["title"] == "uid-gone"
            async with get_session_maker()() as session:
                tombstones = await tombstone_accessors.list_for_owner(session, DEFAULT_USER_ID)
                assert [t.calendar_event_uid for t in tombstones] == ["uid-gone"]
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_sync_persists_the_utc_offset(scratch_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario() -> None:
        from db import get_session_maker
        from db.accessors import calendar_connections as connection_accessors
        from db.models.users import DEFAULT_USER_ID

        sync_module, insert_connection = _prepare(monkeypatch)
        from api.routers.api.app.calendar._sync import sync_calendar

        await insert_connection()
        fake = FakeCalDAV()

        try:
            report = await sync_calendar_session(sync_calendar, fake.transport(), utc_offset=60)
            assert report["failed"] == 0, report
            async with get_session_maker()() as session:
                connection = await connection_accessors.get_connection(session, DEFAULT_USER_ID)
                assert connection is not None and connection.utc_offset_minutes == 60

            await sync_calendar_session(sync_calendar, fake.transport(), utc_offset=-300)
            async with get_session_maker()() as session:
                connection = await connection_accessors.get_connection(session, DEFAULT_USER_ID)
                assert connection is not None and connection.utc_offset_minutes == -300
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_background_run_once_uses_the_stored_offset(
    scratch_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def scenario() -> None:
        from db.models.users import DEFAULT_USER_ID

        _, insert_connection = _prepare(monkeypatch)
        await insert_connection(utc_offset_minutes=42)

        from api.lifespan.startup import calendar_sync as background

        calls: list[tuple[Any, int]] = []

        async def recording_sync(session: Any, user: Any, utc_offset_minutes: int, **kwargs: Any) -> dict[str, Any]:
            calls.append((user.id, utc_offset_minutes))
            return {"created": 0, "updated": 0, "unchanged": 0, "deleted": 0, "failed": 0, "errors": []}

        monkeypatch.setattr(background, "sync_calendar", recording_sync)

        try:
            await background.run_once()
            assert calls == [(DEFAULT_USER_ID, 42)], calls
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_duration_roundtrip_and_synced_dtend(scratch_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario() -> None:
        sync_module, insert_connection = _prepare(monkeypatch)
        from api.routers.api.app.calendar._sync import sync_calendar

        await insert_connection()
        fake = FakeCalDAV()

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                # Issue #8: the API accepts, returns and patches the duration.
                created = (
                    await client.post(
                        "/api/tasks",
                        json={
                            "title": "Long task",
                            "status": "todo",
                            "scheduled_at": "2026-03-15T14:30:00Z",
                            "duration_minutes": 90,
                        },
                    )
                ).json()
                assert created["duration_minutes"] == 90

                response = await client.patch(
                    f"/api/tasks/{created['id']}", json={"duration_minutes": None}
                )
                assert response.json()["duration_minutes"] is None
                response = await client.patch(
                    f"/api/tasks/{created['id']}", json={"duration_minutes": 120}
                )
                assert response.json()["duration_minutes"] == 120

                # Out-of-range durations are refused.
                response = await client.patch(
                    f"/api/tasks/{created['id']}", json={"duration_minutes": 0}
                )
                assert response.status_code == 422

                # The sync writes the own duration as DTEND (14:30 + 120 min).
                report = await sync_calendar_session(sync_calendar, fake.transport(), utc_offset=0)
                assert report["created"] == 1, report
                ics = next(iter(fake.events.values()))["ics"].decode()
                assert "DTSTART:20260315T143000Z" in ics
                assert "DTEND:20260315T163000Z" in ics
        finally:
            await _dispose()

    asyncio.run(scenario())
