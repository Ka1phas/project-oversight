"""Phase 3a against a live Postgres: the CalDAV connection endpoints.

The CalDAV network calls are monkeypatched (no real iCloud here); storage,
encryption at rest and error mapping are exercised for real.

Same gate and scratch-database pattern as ``test_app_pg.py`` (RUN_PG_CONTRACT).
"""

import asyncio
import base64
import os

import pytest

from test_app_pg import _client_app, _dispose, scratch_url  # noqa: F401  (fixture re-export)

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")

TEST_KEY = base64.b64encode(b"k" * 32).decode("ascii")


def test_connection_lifecycle(scratch_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario() -> None:
        import httpx

        from api.routers.api.app.calendar import connection as connection_module
        from api.routers.api.app.calendar._caldav import CaldavError, CalendarInfo
        from api.routers.api.app.calendar._crypto import decrypt_secret
        from db.accessors import calendar_connections as connection_accessors

        # No real network: discovery and probing are swapped for fakes.
        async def fake_discover(username: str, password: str, **kwargs: object) -> list[CalendarInfo]:
            if password == "wrong":
                raise CaldavError("invalid_credentials")
            return [
                CalendarInfo(url="https://caldav.icloud.com/12345/calendars/work/", displayname="Arbeit"),
                CalendarInfo(url="https://caldav.icloud.com/12345/calendars/home/", displayname="Zuhause"),
            ]

        async def fake_probe(username: str, password: str, calendar_url: str, **kwargs: object) -> None:
            if password == "wrong":
                raise CaldavError("invalid_credentials")

        monkeypatch.setattr(connection_module, "discover_calendars", fake_discover)
        monkeypatch.setattr(connection_module, "probe_calendar", fake_probe)
        monkeypatch.setattr(connection_module, "credential_key", lambda: base64.b64decode(TEST_KEY))

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                # Initially not configured.
                response = await client.get("/api/calendar/connection")
                assert response.status_code == 200
                assert response.json() == {"configured": False, "username": None, "calendar_displayname": None, "calendar_url": None}

                # Discovery lists calendars; wrong credentials are refused with the code.
                response = await client.post(
                    "/api/calendar/connection/discover",
                    json={"username": "user@example.com", "password": "pw"},
                )
                assert response.status_code == 200
                assert [c["displayname"] for c in response.json()] == ["Arbeit", "Zuhause"]
                response = await client.post(
                    "/api/calendar/connection/discover",
                    json={"username": "user@example.com", "password": "wrong"},
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "invalid_credentials"

                # Saving verifies against the chosen calendar, then stores encrypted.
                response = await client.post(
                    "/api/calendar/connection",
                    json={
                        "username": "user@example.com",
                        "password": "app-specific-pw",
                        "calendar_url": "https://caldav.icloud.com/12345/calendars/work/",
                        "calendar_displayname": "Arbeit",
                    },
                )
                assert response.status_code == 200
                body = response.json()
                assert body["configured"] is True
                assert body["username"] == "user@example.com"
                assert body["calendar_displayname"] == "Arbeit"
                assert "password" not in body

                # At rest the password is an AES-GCM token, never plaintext.
                from db import get_session_maker

                async with get_session_maker()() as session:
                    from db.models.users import DEFAULT_USER_ID

                    stored = await connection_accessors.get_connection(session, DEFAULT_USER_ID)
                    assert stored is not None
                    assert stored.password_encrypted != "app-specific-pw"
                    assert decrypt_secret(stored.password_encrypted, base64.b64decode(TEST_KEY)) == "app-specific-pw"

                # Wrong credentials on save are refused and store nothing new.
                response = await client.post(
                    "/api/calendar/connection",
                    json={
                        "username": "user@example.com",
                        "password": "wrong",
                        "calendar_url": "https://caldav.icloud.com/12345/calendars/work/",
                        "calendar_displayname": "Arbeit",
                    },
                )
                assert response.status_code == 400

                # DELETE removes the connection.
                response = await client.delete("/api/calendar/connection")
                assert response.status_code == 204
                response = await client.get("/api/calendar/connection")
                assert response.json()["configured"] is False
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_save_without_credential_key_is_refused(scratch_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario() -> None:
        import httpx

        from api.routers.api.app.calendar import connection as connection_module
        from api.routers.api.app.calendar._crypto import CredentialKeyMissingError

        async def fake_probe(username: str, password: str, calendar_url: str, **kwargs: object) -> None:
            return None

        def missing_key() -> bytes:
            raise CredentialKeyMissingError("CALDAV_CREDENTIAL_KEY is not configured")

        monkeypatch.setattr(connection_module, "probe_calendar", fake_probe)
        monkeypatch.setattr(connection_module, "credential_key", missing_key)

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/calendar/connection",
                    json={
                        "username": "user@example.com",
                        "password": "pw",
                        "calendar_url": "https://caldav.icloud.com/12345/calendars/work/",
                        "calendar_displayname": "Arbeit",
                    },
                )
                assert response.status_code == 503
                assert response.json()["detail"] == "credential_key_missing"
        finally:
            await _dispose()

    asyncio.run(scenario())
