"""Issue #13 (trash) against a live Postgres, in a throwaway database.

Covers the soft-delete semantics end to end: hiding (own stamp and parent
chain), the trash list, restore, the individually-stamped-child edge, the
30-day purge with its package cascade, and the sync accessor split
(trashed tasks leave the syncable set but stay in the synced set so their
events get deleted). Same gate and scratch-database pattern as
``test_app_pg.py`` (RUN_PG_CONTRACT).
"""

import asyncio
import os
from datetime import timedelta

import pytest

from test_app_pg import _client_app, _dispose, scratch_url  # noqa: F401  (fixture re-export)

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")


def test_trash_hide_list_restore(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                task = (await client.post("/api/tasks", json={"title": "Trash me"})).json()
                note = (
                    await client.post(f"/api/tasks/{task['id']}/notes", json={"body": "progress"})
                ).json()

                # Soft delete hides the task and its note from every view.
                response = await client.delete(f"/api/tasks/{task['id']}")
                assert response.status_code == 204
                assert (await client.get(f"/api/tasks/{task['id']}")).status_code == 404
                assert (await client.get("/api/tasks")).json() == []
                assert (await client.get("/api/search", params={"q": "Trash"})).json()["tasks"] == []
                assert (await client.get("/api/search", params={"q": "progress"})) .json()["notes"] == []

                # The trash lists the stamped task (its note hides via the parent
                # chain and carries no stamp of its own).
                response = await client.get("/api/trash")
                items = response.json()
                assert [item["kind"] for item in items] == ["task"]
                assert items[0]["id"] == task["id"]
                assert items[0]["title"] == "Trash me"
                assert items[0]["expires_at"] > items[0]["deleted_at"]

                # Restore brings task and note back.
                response = await client.post(f"/api/trash/task/{task['id']}/restore")
                assert response.status_code == 204
                assert (await client.get(f"/api/tasks/{task['id']}")).status_code == 200
                response = await client.get(f"/api/tasks/{task['id']}/notes")
                assert [n["id"] for n in response.json()] == [note["id"]]
                assert (await client.get("/api/trash")).json() == []

                # Restoring again is a 404 — the row is no longer trashed.
                response = await client.post(f"/api/trash/task/{task['id']}/restore")
                assert response.status_code == 404
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_project_package_and_stamped_child(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                project = (await client.post("/api/projects", json={"name": "Package"})).json()
                task = (
                    await client.post(
                        "/api/tasks", json={"title": "Child", "project_id": project["id"]}
                    )
                ).json()
                other = (await client.post("/api/tasks", json={"title": "Standalone"})).json()

                # Trash the child FIRST (own stamp), then the project.
                await client.delete(f"/api/tasks/{task['id']}")
                await client.delete(f"/api/projects/{project['id']}")

                # Everything of the package is hidden; the standalone task lives on.
                assert (await client.get(f"/api/projects/{project['id']}")).status_code == 404
                assert (await client.get(f"/api/tasks/{task['id']}")).status_code == 404
                response = await client.get("/api/tasks")
                assert [t["id"] for t in response.json()] == [other["id"]]

                # The trash shows only the project: the child's parent chain is
                # trashed, so it is part of the project package right now.
                response = await client.get("/api/trash")
                assert [item["kind"] for item in response.json()] == ["project"]

                # Restoring the project brings back the package — but the child
                # kept its own earlier stamp and stays hidden; it now appears in
                # the trash list (parent chain intact again).
                await client.post(f"/api/trash/project/{project['id']}/restore")
                assert (await client.get(f"/api/projects/{project['id']}")).status_code == 200
                assert (await client.get(f"/api/tasks/{task['id']}")).status_code == 404
                response = await client.get("/api/trash")
                items = response.json()
                assert [item["kind"] for item in items] == ["task"]
                assert items[0]["id"] == task["id"]

                # Restoring the child makes it visible again.
                await client.post(f"/api/trash/task/{task['id']}/restore")
                assert (await client.get(f"/api/tasks/{task['id']}")).status_code == 200
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_purge_expired_hard_deletes_the_package(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                project = (await client.post("/api/projects", json={"name": "Old"})).json()
                task = (
                    await client.post(
                        "/api/tasks", json={"title": "Old child", "project_id": project["id"]}
                    )
                ).json()
                note = (
                    await client.post(f"/api/tasks/{task['id']}/notes", json={"body": "old note"})
                ).json()
                link = (
                    await client.post(
                        "/api/links",
                        json={"url": "https://example.com", "task_id": task["id"]},
                    )
                ).json()
                fresh = (await client.post("/api/tasks", json={"title": "Fresh"})).json()

                await client.delete(f"/api/projects/{project['id']}")
                await client.delete(f"/api/tasks/{fresh['id']}")

                # Age the stamps: the project package 31 days, the fresh task 1 day.
                from db import get_session_maker
                from db.models.notes import Note
                from db.models.projects import Project
                from db.models.tasks import Task
                from db.models.users import utcnow
                from sqlalchemy import update

                async with get_session_maker()() as session:
                    old = utcnow() - timedelta(days=31)
                    await session.execute(
                        update(Project).where(Project.id == project["id"]).values(deleted_at=old)
                    )
                    await session.execute(
                        update(Task).where(Task.id == fresh["id"]).values(
                            deleted_at=utcnow() - timedelta(days=1)
                        )
                    )
                    await session.commit()

                # Reading the trash purges the expired package (project, child
                # task, note, link) and keeps the fresh task.
                response = await client.get("/api/trash")
                items = response.json()
                assert [item["kind"] for item in items] == ["task"]
                assert items[0]["id"] == fresh["id"]

                async with get_session_maker()() as session:
                    from sqlalchemy import func, select

                    for model, row_id in (
                        (Project, project["id"]),
                        (Task, task["id"]),
                        (Note, note["id"]),
                    ):
                        count = await session.execute(
                            select(func.count()).select_from(model).where(model.id == row_id)
                        )
                        assert count.scalar() == 0, f"{model.__name__} row should be purged"
                    from db.models.links import Link

                    count = await session.execute(
                        select(func.count()).select_from(Link).where(Link.id == link["id"])
                    )
                    assert count.scalar() == 0, "link row should be purged"
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_sync_accessors_treat_trash_as_deleted(scratch_url: str) -> None:
    async def scenario() -> None:
        from db import get_session_maker
        from db.accessors import tasks as task_accessors
        from db.models.tasks import Task
        from db.models.users import DEFAULT_USER_ID, utcnow

        async with get_session_maker()() as session:
            scheduled = Task(
                owner_id=DEFAULT_USER_ID,
                title="Synced",
                status="todo",
                scheduled_at=utcnow(),
                calendar_event_uid="uid-1",
                calendar_etag='"e1"',
                calendar_synced_at=utcnow(),
            )
            session.add(scheduled)
            await session.commit()
            await session.refresh(scheduled)

            syncable = await task_accessors.list_syncable_tasks(session, DEFAULT_USER_ID)
            assert [t.id for t in syncable] == [scheduled.id]
            synced = await task_accessors.list_synced_tasks(session, DEFAULT_USER_ID)
            assert [t.id for t in synced] == [scheduled.id]

            # Trashing removes the task from the syncable set (its event will be
            # deleted on the next sync) but keeps it in the synced set.
            await task_accessors.delete(session, scheduled)
            syncable = await task_accessors.list_syncable_tasks(session, DEFAULT_USER_ID)
            assert syncable == []
            synced = await task_accessors.list_synced_tasks(session, DEFAULT_USER_ID)
            assert [t.id for t in synced] == [scheduled.id]

            # Restore returns it to the syncable set.
            await task_accessors.restore(session, scheduled)
            syncable = await task_accessors.list_syncable_tasks(session, DEFAULT_USER_ID)
            assert [t.id for t in syncable] == [scheduled.id]

        await _dispose()

    asyncio.run(scenario())
