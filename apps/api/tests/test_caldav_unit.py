"""Unit tests for the CalDAV helpers (phase 3a): crypto round-trip and discovery parsing.

No database needed — discovery runs against an httpx MockTransport serving
canned PROPFIND responses.
"""

import asyncio
import base64

import httpx
import pytest

from api.routers.api.app.calendar._caldav import CaldavError, discover_calendars
from api.routers.api.app.calendar._crypto import (
    CredentialKeyMissingError,
    credential_key,
    decrypt_secret,
    encrypt_secret,
)
from env.caldav import env as caldav_env

TEST_KEY = base64.b64encode(b"k" * 32).decode("ascii")

PRINCIPAL_XML = b"""<?xml version="1.0" encoding="utf-8"?>
<multistatus xmlns="DAV:">
  <response>
    <href>https://caldav.icloud.com/</href>
    <propstat><prop><current-user-principal>
      <href>https://caldav.icloud.com/12345/principal/</href>
    </current-user-principal></prop><status>HTTP/1.1 200 OK</status></propstat>
  </response>
</multistatus>"""

HOME_XML = b"""<?xml version="1.0" encoding="utf-8"?>
<multistatus xmlns="DAV:" xmlns:cal="urn:ietf:params:xml:ns:caldav">
  <response>
    <href>https://caldav.icloud.com/12345/principal/</href>
    <propstat><prop><cal:calendar-home-set>
      <href>https://caldav.icloud.com/12345/calendars/</href>
    </cal:calendar-home-set></prop><status>HTTP/1.1 200 OK</status></propstat>
  </response>
</multistatus>"""

CALENDARS_XML = b"""<?xml version="1.0" encoding="utf-8"?>
<multistatus xmlns="DAV:" xmlns:cal="urn:ietf:params:xml:ns:caldav">
  <response>
    <href>https://caldav.icloud.com/12345/calendars/</href>
    <propstat><prop><displayname/><resourcetype><collection/></resourcetype></prop>
    <status>HTTP/1.1 200 OK</status></propstat>
  </response>
  <response>
    <href>https://caldav.icloud.com/12345/calendars/work/</href>
    <propstat><prop><displayname>Arbeit</displayname>
      <resourcetype><collection/><cal:calendar/></resourcetype></prop>
    <status>HTTP/1.1 200 OK</status></propstat>
  </response>
  <response>
    <href>https://caldav.icloud.com/12345/calendars/home/</href>
    <propstat><prop><displayname>Zuhause</displayname>
      <resourcetype><collection/><cal:calendar/></resourcetype></prop>
    <status>HTTP/1.1 200 OK</status></propstat>
  </response>
  <response>
    <href>https://caldav.icloud.com/12345/calendars/inbox/</href>
    <propstat><prop><displayname>inbox</displayname>
      <resourcetype><collection/><cal:schedule-inbox/></resourcetype></prop>
    <status>HTTP/1.1 200 OK</status></propstat>
  </response>
</multistatus>"""


def _transport(status_first: int = 207) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "PROPFIND"
        assert request.headers.get("authorization", "").startswith("Basic ")
        path = request.url.path
        if path in ("/", ""):
            return httpx.Response(status_first, content=PRINCIPAL_XML)
        if path == "/12345/principal/":
            return httpx.Response(207, content=HOME_XML)
        if path == "/12345/calendars/":
            return httpx.Response(207, content=CALENDARS_XML)
        return httpx.Response(404)

    return httpx.MockTransport(handler)


class TestCrypto:
    def test_round_trip(self) -> None:
        key = base64.b64decode(TEST_KEY)
        token = encrypt_secret("app-specific-password", key)
        assert token != "app-specific-password"
        assert decrypt_secret(token, key) == "app-specific-password"

    def test_fresh_nonce_per_encryption(self) -> None:
        key = base64.b64decode(TEST_KEY)
        assert encrypt_secret("same", key) != encrypt_secret("same", key)

    def test_wrong_key_fails(self) -> None:
        key = base64.b64decode(TEST_KEY)
        token = encrypt_secret("secret", key)
        with pytest.raises(Exception):
            decrypt_secret(token, base64.b64decode(base64.b64encode(b"x" * 32)))

    def test_credential_key_missing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(caldav_env, "caldav_credential_key", None)
        with pytest.raises(CredentialKeyMissingError):
            credential_key()

    def test_credential_key_reads_the_setting(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(caldav_env, "caldav_credential_key", TEST_KEY)
        assert credential_key() == b"k" * 32


class TestDiscovery:
    def test_discovers_calendar_collections_only(self) -> None:
        async def scenario() -> None:
            calendars = await discover_calendars(
                "user@example.com", "pw", transport=_transport()
            )
            assert [c.displayname for c in calendars] == ["Arbeit", "Zuhause"]
            assert [c.url for c in calendars] == [
                "https://caldav.icloud.com/12345/calendars/work/",
                "https://caldav.icloud.com/12345/calendars/home/",
            ]

        asyncio.run(scenario())

    def test_invalid_credentials(self) -> None:
        async def scenario() -> None:
            with pytest.raises(CaldavError) as info:
                await discover_calendars(
                    "user@example.com", "wrong", transport=_transport(401)
                )
            assert info.value.code == "invalid_credentials"

        asyncio.run(scenario())

    def test_unparseable_response(self) -> None:
        async def scenario() -> None:
            def handler(request: httpx.Request) -> httpx.Response:
                return httpx.Response(207, content=b"not xml")

            with pytest.raises(CaldavError) as info:
                await discover_calendars(
                    "user@example.com", "pw", transport=httpx.MockTransport(handler)
                )
            assert info.value.code == "discovery_failed"

        asyncio.run(scenario())
