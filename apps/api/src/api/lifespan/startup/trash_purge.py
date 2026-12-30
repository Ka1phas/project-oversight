"""Startup hook: purge trash rows older than 30 days (issue #13).

Runs once per API start; the trash list endpoint purges again on every read, so
the view is fresh even while the process keeps running.
"""

from db import get_session_maker
from db.accessors import trash as trash_accessors
from fastapi import FastAPI


async def startup(app: FastAPI) -> None:
    async with get_session_maker()() as session:
        counts = await trash_accessors.purge_expired(session)
    if any(counts.values()):
        app.state.last_trash_purge = counts
