"""Issue #12 (subtasks) against a live Postgres, in a throwaway database.

Covers the checklist CRUD (inheritance, one level, list exclusion, planning and
recurrence guards), the trash parent chain (subtasks hide with the parent,
individually stamped children stay hidden), and the purge package (an expired
parent takes its subtasks). Same gate and scratch-database pattern as
``test_app_pg.py`` (RUN_PG_CONTRACT).
"""

import asyncio
import os
from datetime import timedelta

import pytest

from test_app_pg import _client_app, _dispose, scratch_url  # noqa: F401  (fixture re-export)

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")


def test_subtask_crud_and_guards(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                project = (await client.post("/api/projects", json={"name": "P"})).json()
                category = (await client.post("/api/categories", json={"name": "C"})).json()
                parent = (
                    await client.post(
                        "/api/tasks",
                        json={
                            "title": "Parent",
                            "project_id": project["id"],
                            "category_id": category["id"],
                            "scheduled_at": "2026-03-15T14:30:00Z",
                        },
                    )
                ).json()

                # Create two subtasks: they inherit project/category and start open.
                response = await client.post(
                    f"/api/tasks/{parent['id']}/subtasks", json={"title": "Step one"}
                )
                assert response.status_code == 201
                first = response.json()
                assert first["parent_id"] == parent["id"]
                assert first["project_id"] == project["id"]
                assert first["category_id"] == category["id"]
                assert first["status"] == "todo"
                second = (
                    await client.post(f"/api/tasks/{parent['id']}/subtasks", json={"title": "Step two"})
                ).json()

                # The checklist lists them in order; the parent is not a subtask.
                response = await client.get(f"/api/tasks/{parent['id']}/subtasks")
                assert [s["id"] for s in response.json()] == [first["id"], second["id"]]
                assert (await client.get(f"/api/tasks/{parent['id']}")).json()["parent_id"] is None

                # One level only: a subtask cannot have subtasks.
                response = await client.post(
                    f"/api/tasks/{first['id']}/subtasks", json={"title": "Too deep"}
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "subtask_one_level"

                # Subtasks stay out of every list, search, today and the calendar.
                assert [t["id"] for t in (await client.get("/api/tasks")).json()] == [parent["id"]]
                assert (await client.get("/api/search", params={"q": "Step"})).json()["tasks"] == []
                today = (await client.get("/api/today", params={"date": "2026-03-15", "utc_offset": 0})).json()
                flat = [
                    t["id"] for group in ("overdue", "scheduled_today", "due_today") for t in today[group]
                ]
                assert flat == [parent["id"]], today
                calendar = (await client.get("/api/calendar", params={"from": "2026-03-01", "to": "2026-03-31"})).json()
                assert [t["id"] for t in calendar] == [parent["id"]]

                # The syncable set excludes subtasks (accessor level).
                from db import get_session_maker
                from db.accessors import tasks as task_accessors
                from db.models.users import DEFAULT_USER_ID

                async with get_session_maker()() as session:
                    syncable = await task_accessors.list_syncable_tasks(session, DEFAULT_USER_ID)
                    assert [str(t.id) for t in syncable] == [parent["id"]]

                # Toggling works through the normal patch endpoint.
                response = await client.patch(f"/api/tasks/{first['id']}", json={"status": "done"})
                assert response.status_code == 200
                assert response.json()["status"] == "done"

                # Guards: no own planning, no recurrence on subtasks.
                response = await client.patch(
                    f"/api/tasks/{first['id']}", json={"scheduled_at": "2026-03-16T09:00:00Z"}
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "subtask_no_planning"
                response = await client.put(
                    f"/api/tasks/{first['id']}/recurrence",
                    json={"rrule": "FREQ=DAILY", "start_date": "2026-03-01"},
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "subtask_no_recurrence"
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_subtask_trash_chain(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                parent = (await client.post("/api/tasks", json={"title": "Parent"})).json()
                child = (
                    await client.post(f"/api/tasks/{parent['id']}/subtasks", json={"title": "Child"})
                ).json()
                stamped = (
                    await client.post(f"/api/tasks/{parent['id']}/subtasks", json={"title": "Stamped"})
                ).json()

                # Stamp one child first, then trash the parent.
                await client.delete(f"/api/tasks/{stamped['id']}")
                await client.delete(f"/api/tasks/{parent['id']}")

                # The whole package is hidden; the trash shows only the parent.
                assert (await client.get(f"/api/tasks/{child['id']}")).status_code == 404
                response = await client.get("/api/trash")
                assert [i["kind"] for i in response.json()] == ["task"]
                assert response.json()[0]["id"] == parent["id"]

                # Restoring the parent brings back the unstamped child only;
                # the individually stamped child stays hidden and listable.
                await client.post(f"/api/trash/task/{parent['id']}/restore")
                assert (await client.get(f"/api/tasks/{child['id']}")).status_code == 200
                assert (await client.get(f"/api/tasks/{stamped['id']}")).status_code == 404
                response = await client.get(f"/api/tasks/{parent['id']}/subtasks")
                assert [s["id"] for s in response.json()] == [child["id"]]
                response = await client.get("/api/trash")
                assert [i["id"] for i in response.json()] == [stamped["id"]]
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_purge_takes_the_subtask_package(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                parent = (await client.post("/api/tasks", json={"title": "Parent"})).json()
                child = (
                    await client.post(f"/api/tasks/{parent['id']}/subtasks", json={"title": "Child"})
                ).json()
                await client.delete(f"/api/tasks/{parent['id']}")

                # Age the parent's stamp past the retention and purge via the list.
                from db import get_session_maker
                from db.models.tasks import Task
                from db.models.users import utcnow
                from sqlalchemy import func, select, update

                async with get_session_maker()() as session:
                    await session.execute(
                        update(Task)
                        .where(Task.id == parent["id"])
                        .values(deleted_at=utcnow() - timedelta(days=31))
                    )
                    await session.commit()

                response = await client.get("/api/trash")
                assert response.status_code == 200
                assert response.json() == []

                async with get_session_maker()() as session:
                    for row_id in (parent["id"], child["id"]):
                        count = await session.execute(
                            select(func.count()).select_from(Task).where(Task.id == row_id)
                        )
                        assert count.scalar() == 0, f"task {row_id} should be purged"
        finally:
            await _dispose()

    asyncio.run(scenario())
