"""Startup hook: the automatic CalDAV push sync (issue #7).

Runs one sync at API start and then every 30 minutes for every owner with a
calendar connection — independent of any open browser. All-day plannings use
the offset stored on the connection by the last manual sync. Reports go to the
log only; the manual sync button in the settings keeps its UI report.
"""

import asyncio
import logging

from fastapi import FastAPI

from db import get_session_maker
from db.accessors import calendar_connections as connection_accessors
from db.accessors import users as user_accessors

from api.routers.api.app.calendar._sync import sync_calendar

log = logging.getLogger(__name__)

SYNC_INTERVAL_SECONDS = 30 * 60


async def run_once() -> None:
    """Sync every connected owner once; failures are logged, never raised."""
    async with get_session_maker()() as session:
        for connection in await connection_accessors.list_all(session):
            user = await user_accessors.get_user(session, connection.owner_id)
            if user is None:
                continue
            try:
                report = await sync_calendar(session, user, connection.utc_offset_minutes)
            except Exception:
                log.exception("automatic calendar sync failed for owner %s", connection.owner_id)
                continue
            log.info("automatic calendar sync for owner %s: %s", connection.owner_id, report)


async def _loop() -> None:
    while True:
        await run_once()
        await asyncio.sleep(SYNC_INTERVAL_SECONDS)


async def startup(app: FastAPI) -> None:
    app.state.calendar_sync_task = asyncio.create_task(_loop())
