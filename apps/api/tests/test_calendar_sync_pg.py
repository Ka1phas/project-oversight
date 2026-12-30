"""Phase 3b against a live Postgres: the push sync against a fake CalDAV server.

The fake speaks just enough CalDAV (PUT/GET/DELETE with etag semantics) to
exercise the whole sync loop: create, skip-unchanged, update, delete,
external-change healing. Same gate and scratch-database pattern as
``test_app_pg.py`` (RUN_PG_CONTRACT).
"""

import asyncio
import base64
import os
from typing import Any

import httpx
import pytest

from test_app_pg import _client_app, _dispose, scratch_url  # noqa: F401  (fixture re-export)

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")

TEST_KEY_BYTES = b"k" * 32
TEST_KEY_B64 = base64.b64encode(TEST_KEY_BYTES).decode("ascii")
CALENDAR_URL = "https://caldav.icloud.com/12345/calendars/work/"


class FakeCalDAV:
    """In-memory CalDAV event store with etag semantics."""

    def __init__(self) -> None:
        self.events: dict[str, dict[str, Any]] = {}
        self.counter = 0
        self.puts = 0

    def transport(self) -> httpx.MockTransport:
        def handler(request: httpx.Request) -> httpx.Response:
            url = str(request.url)
            if request.method == "PUT":
                self.puts += 1
                existing = self.events.get(url)
                if request.headers.get("if-none-match") == "*" and existing is not None:
                    return httpx.Response(412)
                if_match = request.headers.get("if-match")
                if if_match is not None and (existing is None or existing["etag"] != if_match):
                    return httpx.Response(412)
                self.counter += 1
                etag = f'"etag-{self.counter}"'
                self.events[url] = {"ics": request.content, "etag": etag}
                return httpx.Response(201, headers={"ETag": etag})
            if request.method == "GET":
                existing = self.events.get(url)
                if existing is None:
                    return httpx.Response(404)
                return httpx.Response(200, content=existing["ics"], headers={"ETag": existing["etag"]})
            if request.method == "DELETE":
                existing = self.events.get(url)
                if existing is None:
                    return httpx.Response(404)
                if_match = request.headers.get("if-match")
                if if_match is not None and existing["etag"] != if_match:
                    return httpx.Response(412)
                del self.events[url]
                return httpx.Response(204)
            return httpx.Response(405)

        return httpx.MockTransport(handler)


def test_push_sync_lifecycle(scratch_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario() -> None:
        from db import get_session_maker
        from db.accessors import calendar_connections as connection_accessors
        from db.accessors import tasks as task_accessors
        from db.models.calendar_connections import CalendarConnection
        from db.models.users import DEFAULT_USER_ID

        from api.routers.api.app.calendar import _sync as sync_module
        from api.routers.api.app.calendar._crypto import encrypt_secret
        from api.routers.api.app.calendar._sync import sync_calendar

        monkeypatch.setattr(sync_module, "credential_key", lambda: TEST_KEY_BYTES)
        fake = FakeCalDAV()
        transport = fake.transport()

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                # Connection row, stored encrypted like the router does.
                async with get_session_maker()() as session:
                    await connection_accessors.save_connection(
                        session,
                        CalendarConnection(
                            owner_id=DEFAULT_USER_ID,
                            username="user@example.com",
                            password_encrypted=encrypt_secret("pw", TEST_KEY_BYTES),
                            calendar_url=CALENDAR_URL,
                            calendar_displayname="Arbeit",
                        ),
                    )

                # Two syncable tasks, one series (template + instance), one done task.
                timed = (
                    await client.post(
                        "/api/tasks",
                        json={
                            "title": "Timed task",
                            "status": "todo",
                            "scheduled_at": "2026-03-15T14:30:00Z",
                        },
                    )
                ).json()
                allday = (
                    await client.post(
                        "/api/tasks",
                        json={
                            "title": "All-day task",
                            "status": "todo",
                            "scheduled_at": "2026-03-14T23:00:00Z",
                            "scheduled_all_day": True,
                        },
                    )
                ).json()
                template = (await client.post("/api/tasks", json={"title": "Series"})).json()
                await client.put(
                    f"/api/tasks/{template['id']}/recurrence",
                    json={"rrule": "FREQ=DAILY", "start_date": "2026-03-01"},
                )
                done = (
                    await client.post(
                        "/api/tasks",
                        json={
                            "title": "Done task",
                            "status": "todo",
                            "scheduled_at": "2026-03-16T09:00:00Z",
                        },
                    )
                ).json()
                await client.patch(f"/api/tasks/{done['id']}", json={"status": "done"})

                async def row(task_id: str) -> Any:
                    async with get_session_maker()() as session:
                        return await task_accessors.get_task(session, DEFAULT_USER_ID, task_id)

                # --- Sync 1: creates the two one-off events plus the series event.
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=-60)
                assert report["created"] == 3, report
                assert report["failed"] == 0, report
                assert len(fake.events) == 3
                timed_row = await row(timed["id"])
                allday_row = await row(allday["id"])
                assert timed_row.calendar_event_uid is not None
                assert timed_row.calendar_etag is not None
                assert timed_row.calendar_synced_at == timed_row.updated_at
                allday_ics = fake.events[
                    f"{CALENDAR_URL}{allday_row.calendar_event_uid}.ics"
                ]["ics"].decode()
                assert "DTSTART;VALUE=DATE:20260315" in allday_ics
                assert "DTEND;VALUE=DATE:20260316" in allday_ics
                timed_ics = fake.events[
                    f"{CALENDAR_URL}{timed_row.calendar_event_uid}.ics"
                ]["ics"].decode()
                assert "DTSTART:20260315T143000Z" in timed_ics
                assert "DTEND:20260315T153000Z" in timed_ics
                # The series template carries the series event (issue #10); the instance
                # and the done task were not synced.
                assert (await row(template["id"])).calendar_event_uid is not None
                assert (await row(done["id"])).calendar_event_uid is None

                # --- Sync 2: everything unchanged, no PUTs.
                puts_before = fake.puts
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=-60)
                assert report["unchanged"] == 3, report
                assert report["created"] == 0 and report["updated"] == 0
                assert fake.puts == puts_before

                # --- Sync 3: editing a task updates its event.
                await client.patch(f"/api/tasks/{timed['id']}", json={"title": "Timed task v2"})
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=-60)
                assert report["updated"] == 1 and report["unchanged"] == 2, report
                timed_row = await row(timed["id"])
                timed_ics = fake.events[
                    f"{CALENDAR_URL}{timed_row.calendar_event_uid}.ics"
                ]["ics"].decode()
                assert "SUMMARY:Timed task v2" in timed_ics

                # --- Sync 4: completing a task deletes its event.
                await client.patch(f"/api/tasks/{allday['id']}", json={"status": "done"})
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=-60)
                assert report["deleted"] == 1, report
                assert len(fake.events) == 2  # the timed task and the series remain
                allday_row = await row(allday["id"])
                assert allday_row.calendar_event_uid is None

                # --- Sync 5: an event deleted externally is recreated.
                timed_row = await row(timed["id"])
                del fake.events[f"{CALENDAR_URL}{timed_row.calendar_event_uid}.ics"]
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=-60)
                assert report["updated"] == 1 and report["failed"] == 0, report
                assert len(fake.events) == 2

                # --- Sync 6: an event modified externally is overwritten.
                timed_row = await row(timed["id"])
                url = f"{CALENDAR_URL}{timed_row.calendar_event_uid}.ics"
                fake.events[url] = {"ics": b"BEGIN:VCALENDAR\r\nSUMMARY:Foreign edit\r\nEND:VCALENDAR", "etag": '"foreign"'}
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=-60)
                assert report["updated"] == 1 and report["failed"] == 0, report
                assert b"Timed task v2" in fake.events[url]["ics"]
        finally:
            await _dispose()

    asyncio.run(scenario())


async def sync_calendar_session(sync_calendar: Any, transport: httpx.MockTransport, utc_offset: int) -> dict[str, Any]:
    """Run the sync inside its own session, like the router does."""
    from db import get_session_maker
    from db.accessors import users as user_accessors

    async with get_session_maker()() as session:
        user = await user_accessors.get_default_user(session)
        assert user is not None
        return await sync_calendar(session, user, utc_offset, transport=transport)


def test_sync_router_without_connection(scratch_url: str) -> None:
    async def scenario() -> None:
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                response = await client.post("/api/calendar/sync")
                assert response.status_code == 400
                assert response.json()["detail"] == "no_connection"
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_sync_router_report_shape(scratch_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario() -> None:
        from api.routers.api.app.calendar import sync as sync_router

        async def fake_run(session: Any, user: Any, utc_offset: int) -> dict[str, Any]:
            return {
                "created": 1,
                "updated": 2,
                "unchanged": 3,
                "deleted": 4,
                "failed": 1,
                "errors": [{"task_id": "00000000-0000-4000-8000-000000000001", "title": "X", "code": "connection_failed"}],
            }

        monkeypatch.setattr(sync_router, "run_sync", fake_run)
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                response = await client.post("/api/calendar/sync", params={"utc_offset": -60})
                assert response.status_code == 200
                body = response.json()
                assert body["created"] == 1 and body["updated"] == 2
                assert body["unchanged"] == 3 and body["deleted"] == 4
                assert body["failed"] == 1
                assert body["errors"][0]["code"] == "connection_failed"
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_series_sync_lifecycle(scratch_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """Issue #10: one all-day RRULE event per template; instances stay out (v1)."""

    async def scenario() -> None:
        from db import get_session_maker
        from db.accessors import calendar_connections as connection_accessors
        from db.accessors import tasks as task_accessors
        from db.models.calendar_connections import CalendarConnection
        from db.models.users import DEFAULT_USER_ID

        from api.routers.api.app.calendar import _sync as sync_module
        from api.routers.api.app.calendar._crypto import encrypt_secret
        from api.routers.api.app.calendar._sync import sync_calendar

        monkeypatch.setattr(sync_module, "credential_key", lambda: TEST_KEY_BYTES)
        fake = FakeCalDAV()
        transport = fake.transport()

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                async with get_session_maker()() as session:
                    await connection_accessors.save_connection(
                        session,
                        CalendarConnection(
                            owner_id=DEFAULT_USER_ID,
                            username="user@example.com",
                            password_encrypted=encrypt_secret("pw", TEST_KEY_BYTES),
                            calendar_url=CALENDAR_URL,
                            calendar_displayname="Arbeit",
                        ),
                    )

                # An all-day weekly series: template + one spawned instance.
                template = (
                    await client.post(
                        "/api/tasks", json={"title": "Weekly review", "scheduled_all_day": True}
                    )
                ).json()
                response = await client.put(
                    f"/api/tasks/{template['id']}/recurrence",
                    json={"rrule": "FREQ=WEEKLY;BYDAY=MO", "start_date": "2026-03-02"},
                )
                assert response.status_code == 200
                spawned = response.json()["spawned"]
                assert spawned is not None

                async def row(task_id: str) -> Any:
                    async with get_session_maker()() as session:
                        return await task_accessors.get_task(session, DEFAULT_USER_ID, task_id)

                async def raw_row(task_id: str) -> Any:
                    """Unfiltered read — get_task hides trashed rows."""
                    from sqlalchemy import select

                    from db.models.tasks import Task

                    async with get_session_maker()() as session:
                        result = await session.execute(select(Task).where(Task.id == task_id))
                        return result.scalars().first()

                def event_ics(task_row: Any) -> str:
                    return fake.events[f"{CALENDAR_URL}{task_row.calendar_event_uid}.ics"][
                        "ics"
                    ].decode()

                # --- Sync 1: exactly one event — the series; the instance stays out.
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=-60)
                assert report["created"] == 1 and report["failed"] == 0, report
                assert len(fake.events) == 1
                template_row = await row(template["id"])
                assert template_row.calendar_event_uid is not None
                assert (await row(spawned["id"])).calendar_event_uid is None
                ics = event_ics(template_row)
                assert "DTSTART;VALUE=DATE:20260302" in ics  # the Monday
                assert "DTEND;VALUE=DATE:20260303" in ics
                assert "RRULE:FREQ=WEEKLY;BYDAY=MO" in ics
                assert "SUMMARY:Weekly review" in ics

                # --- Sync 2: unchanged, no PUTs.
                puts_before = fake.puts
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=-60)
                assert report["unchanged"] == 1 and report["created"] == 0, report
                assert fake.puts == puts_before

                # --- Sync 3: a template edit re-pushes the series event.
                await client.patch(f"/api/tasks/{template['id']}", json={"title": "Weekly review v2"})
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=-60)
                assert report["updated"] == 1, report
                ics = event_ics(await row(template["id"]))
                assert "SUMMARY:Weekly review v2" in ics
                assert "RRULE:FREQ=WEEKLY;BYDAY=MO" in ics

                # --- Sync 4: a rule change re-pushes with the new RRULE.
                response = await client.put(
                    f"/api/tasks/{template['id']}/recurrence",
                    json={"rrule": "FREQ=DAILY", "start_date": "2026-03-02"},
                )
                assert response.status_code == 200
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=-60)
                assert report["updated"] == 1, report
                assert "RRULE:FREQ=DAILY" in event_ics(await row(template["id"]))

                # --- Sync 5: trashing the template deletes the series event.
                response = await client.delete(f"/api/tasks/{template['id']}")
                assert response.status_code == 204
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=-60)
                assert report["deleted"] == 1, report
                assert len(fake.events) == 0
                assert (await raw_row(template["id"])).calendar_event_uid is None

                # --- Sync 6: restore + stop the series. The template (no
                # scheduled_at of its own) gets no event; the instance, now a
                # one-off all-day task, is synced as a single event.
                await client.post(f"/api/trash/task/{template['id']}/restore")
                response = await client.delete(f"/api/tasks/{template['id']}/recurrence")
                assert response.status_code == 204
                report = await sync_calendar_session(sync_calendar, transport, utc_offset=-60)
                assert report["created"] == 1 and report["deleted"] == 0, report
                assert len(fake.events) == 1
                assert (await row(template["id"])).calendar_event_uid is None
                instance_row = await row(spawned["id"])
                assert instance_row.calendar_event_uid is not None
                ics = event_ics(instance_row)
                assert "RRULE" not in ics
                assert "DTSTART;VALUE=DATE:20260302" in ics
        finally:
            await _dispose()

    asyncio.run(scenario())
