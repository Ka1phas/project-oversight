"""Issue #15 (task dependencies) against a live Postgres, in a throwaway database.

Covers the edge CRUD with its guards (self, duplicate, cycle, subtask), the
dynamic block semantics (done/trashed blockers stop blocking without deleting
the edge), the blocked_by attachment in list/detail/today, and the purge
cascade. Same gate and scratch-database pattern as ``test_app_pg.py``
(RUN_PG_CONTRACT).
"""

import asyncio
import os
from datetime import timedelta

import pytest

from test_app_pg import _client_app, _dispose, scratch_url  # noqa: F401  (fixture re-export)

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")


async def _make_task(client, title: str, **extra) -> dict:
    response = await client.post("/api/tasks", json={"title": title, **extra})
    assert response.status_code == 201, response.text
    return response.json()


def test_dependency_crud_and_guards(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                a = await _make_task(client, "A")
                b = await _make_task(client, "B")

                # Add the edge: A is blocked by B.
                response = await client.post(
                    f"/api/tasks/{a['id']}/dependencies", json={"blocked_by_id": b["id"]}
                )
                assert response.status_code == 201, response.text
                assert response.json()["blocked_by"] == ["B"]

                # The list and detail views carry the blocker titles.
                tasks = (await client.get("/api/tasks")).json()
                by_id = {t["id"]: t for t in tasks}
                assert by_id[a["id"]]["blocked_by"] == ["B"]
                assert by_id[b["id"]]["blocked_by"] == []
                detail = (await client.get(f"/api/tasks/{a['id']}")).json()
                assert detail["blocked_by"] == ["B"]

                # Both directions are listed for the detail UI.
                response = await client.get(f"/api/tasks/{a['id']}/dependencies")
                assert [t["title"] for t in response.json()["blocked_by"]] == ["B"]
                assert response.json()["blocking"] == []
                response = await client.get(f"/api/tasks/{b['id']}/dependencies")
                assert [t["title"] for t in response.json()["blocking"]] == ["A"]

                # Guards: duplicate, self, subtask involvement.
                response = await client.post(
                    f"/api/tasks/{a['id']}/dependencies", json={"blocked_by_id": b["id"]}
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "dependency_exists"
                response = await client.post(
                    f"/api/tasks/{a['id']}/dependencies", json={"blocked_by_id": a["id"]}
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "dependency_self"
                subtask = (
                    await client.post(f"/api/tasks/{a['id']}/subtasks", json={"title": "Sub"})
                ).json()
                response = await client.post(
                    f"/api/tasks/{subtask['id']}/dependencies", json={"blocked_by_id": b["id"]}
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "dependency_subtask"
                response = await client.post(
                    f"/api/tasks/{a['id']}/dependencies", json={"blocked_by_id": subtask["id"]}
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "dependency_subtask"

                # Remove works; removing again is a 404.
                response = await client.delete(f"/api/tasks/{a['id']}/dependencies/{b['id']}")
                assert response.status_code == 204
                assert (await client.get(f"/api/tasks/{a['id']}")).json()["blocked_by"] == []
                response = await client.delete(f"/api/tasks/{a['id']}/dependencies/{b['id']}")
                assert response.status_code == 404
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_dynamic_block_semantics(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                a = await _make_task(client, "A", scheduled_at="2026-03-15T09:00:00Z")
                b = await _make_task(client, "B")
                await client.post(f"/api/tasks/{a['id']}/dependencies", json={"blocked_by_id": b["id"]})

                # Today carries the badge data too.
                today = (await client.get("/api/today", params={"date": "2026-03-15", "utc_offset": 0})).json()
                scheduled = today["scheduled_today"]
                assert [t["blocked_by"] for t in scheduled] == [["B"]]

                # Done blocker: the block lifts, but the edge remains.
                await client.patch(f"/api/tasks/{b['id']}", json={"status": "done"})
                assert (await client.get(f"/api/tasks/{a['id']}")).json()["blocked_by"] == []
                response = await client.get(f"/api/tasks/{a['id']}/dependencies")
                assert [t["title"] for t in response.json()["blocked_by"]] == ["B"]

                # Reopening the blocker re-blocks (dynamic semantics).
                await client.patch(f"/api/tasks/{b['id']}", json={"status": "todo"})
                assert (await client.get(f"/api/tasks/{a['id']}")).json()["blocked_by"] == ["B"]

                # Trashing the blocker lifts the block; restoring re-blocks.
                await client.delete(f"/api/tasks/{b['id']}")
                assert (await client.get(f"/api/tasks/{a['id']}")).json()["blocked_by"] == []
                trash = (await client.get("/api/trash")).json()
                await client.post(f"/api/trash/task/{b['id']}/restore")
                assert (await client.get(f"/api/tasks/{a['id']}")).json()["blocked_by"] == ["B"]
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_dependency_cycle_is_rejected(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                a = await _make_task(client, "A")
                b = await _make_task(client, "B")
                c = await _make_task(client, "C")
                await client.post(f"/api/tasks/{a['id']}/dependencies", json={"blocked_by_id": b["id"]})
                await client.post(f"/api/tasks/{b['id']}/dependencies", json={"blocked_by_id": c["id"]})

                # C blocked by A would close the loop A→B→C→A.
                response = await client.post(
                    f"/api/tasks/{c['id']}/dependencies", json={"blocked_by_id": a["id"]}
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "dependency_cycle"

                # A direct back-edge is a cycle too.
                response = await client.post(
                    f"/api/tasks/{b['id']}/dependencies", json={"blocked_by_id": a["id"]}
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "dependency_cycle"
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_purge_cascades_the_edges(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                a = await _make_task(client, "A")
                b = await _make_task(client, "B")
                await client.post(f"/api/tasks/{a['id']}/dependencies", json={"blocked_by_id": b["id"]})
                await client.delete(f"/api/tasks/{b['id']}")

                from db import get_session_maker
                from db.models.task_dependencies import TaskDependency
                from db.models.tasks import Task
                from db.models.users import utcnow
                from sqlalchemy import func, select, update

                async with get_session_maker()() as session:
                    await session.execute(
                        update(Task)
                        .where(Task.id == b["id"])
                        .values(deleted_at=utcnow() - timedelta(days=31))
                    )
                    await session.commit()

                await client.get("/api/trash")  # purges the expired blocker

                async with get_session_maker()() as session:
                    count = await session.execute(select(func.count()).select_from(TaskDependency))
                    assert count.scalar() == 0, "the edge should be cascade-deleted"
        finally:
            await _dispose()

    asyncio.run(scenario())
