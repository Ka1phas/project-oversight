"""Minimal async CalDAV client for iCloud (phase 3a): discovery only.

Three PROPFIND steps — current-user-principal → calendar-home-set → the
home's collections — yield the account's calendars. Parsing matches on local
names ("{*}href") so mild namespace variations across servers do not break it.
Sync (VEVENT push) builds on this client in phase 3b.
"""

from dataclasses import dataclass
from xml.etree import ElementTree as ET
from urllib.parse import urljoin

import httpx

ICLOUD_CALDAV_URL = "https://caldav.icloud.com"
_TIMEOUT_SECONDS = 15.0

_PRINCIPAL_BODY = b"""<?xml version="1.0" encoding="utf-8"?>
<propfind xmlns="DAV:"><prop><current-user-principal/></prop></propfind>"""

_HOME_BODY = b"""<?xml version="1.0" encoding="utf-8"?>
<propfind xmlns="DAV:" xmlns:cal="urn:ietf:params:xml:ns:caldav">
  <prop><cal:calendar-home-set/></prop>
</propfind>"""

_CALENDARS_BODY = b"""<?xml version="1.0" encoding="utf-8"?>
<propfind xmlns="DAV:" xmlns:cal="urn:ietf:params:xml:ns:caldav">
  <prop><displayname/><resourcetype/></prop>
</propfind>"""


class CaldavError(Exception):
    """A discovery failure with a machine-readable ``code`` for the API boundary."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class CalendarInfo:
    url: str
    displayname: str


def _localname(tag: str) -> str:
    return tag.rpartition("}")[2]


def _first_href_within(element: ET.Element) -> str | None:
    """The first ``<href>`` anywhere inside ``element``."""
    for child in element.iter():
        if _localname(child.tag) == "href" and child.text:
            return child.text.strip()
    return None


def _first_prop_href(root: ET.Element, prop: str) -> str | None:
    """The href inside the first ``<prop>`` property of the given local name."""
    for element in root.iter():
        if _localname(element.tag) == prop:
            return _first_href_within(element)
    return None


def _propfind_response(response: httpx.Response) -> ET.Element:
    if response.status_code == 401:
        raise CaldavError("invalid_credentials")
    if response.status_code >= 400:
        raise CaldavError("connection_failed")
    try:
        return ET.fromstring(response.content)
    except ET.ParseError as cause:
        raise CaldavError("discovery_failed") from cause


async def _propfind(
    client: httpx.AsyncClient, url: str, body: bytes, depth: str
) -> ET.Element:
    try:
        response = await client.request(
            "PROPFIND", url, content=body, headers={"Depth": depth}
        )
    except httpx.HTTPError as cause:
        raise CaldavError("connection_failed") from cause
    return _propfind_response(response)


async def discover_calendars(
    username: str,
    password: str,
    *,
    server_url: str = ICLOUD_CALDAV_URL,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[CalendarInfo]:
    """The account's calendars (VEVENT collections), via principal → home → collections."""
    async with httpx.AsyncClient(
        auth=(username, password),
        follow_redirects=True,
        timeout=_TIMEOUT_SECONDS,
        transport=transport,
    ) as client:
        root = await _propfind(client, server_url, _PRINCIPAL_BODY, "0")
        principal = _first_prop_href(root, "current-user-principal")
        if principal is None:
            raise CaldavError("discovery_failed")

        root = await _propfind(client, urljoin(server_url, principal), _HOME_BODY, "0")
        home = _first_prop_href(root, "calendar-home-set")
        if home is None:
            raise CaldavError("discovery_failed")
        home_url = urljoin(server_url, home)

        root = await _propfind(client, home_url, _CALENDARS_BODY, "1")

    calendars: list[CalendarInfo] = []
    for response_element in root.iter():
        if _localname(response_element.tag) != "response":
            continue
        href = _first_href_within(response_element)
        if href is None:
            continue
        # A calendar collection carries the CalDAV calendar resourcetype.
        is_calendar = any(
            element.tag == "{urn:ietf:params:xml:ns:caldav}calendar"
            for element in response_element.iter()
        )
        if not is_calendar:
            continue
        displayname = ""
        for element in response_element.iter():
            if _localname(element.tag) == "displayname" and element.text:
                displayname = element.text.strip()
                break
        calendars.append(
            CalendarInfo(url=urljoin(home_url, href), displayname=displayname)
        )
    if not calendars:
        raise CaldavError("no_calendars")
    return calendars


async def probe_calendar(
    username: str,
    password: str,
    calendar_url: str,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> None:
    """Verify the credentials and the calendar URL with a Depth:0 PROPFIND."""
    async with httpx.AsyncClient(
        auth=(username, password),
        follow_redirects=True,
        timeout=_TIMEOUT_SECONDS,
        transport=transport,
    ) as client:
        await _propfind(client, calendar_url, _CALENDARS_BODY, "0")
