"""Shutdown hook: stop the automatic calendar sync task (issue #7).

Default order (0): runs before the database hook (-100) disposes the engine,
so the task's last queries still have a database. Cancelling interrupts a
sync in flight; the next API start syncs again.
"""

import asyncio

from fastapi import FastAPI


async def shutdown(app: FastAPI) -> None:
    task = getattr(app.state, "calendar_sync_task", None)
    if task is None:
        return
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
