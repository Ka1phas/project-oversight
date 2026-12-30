"""Issue #14 (data import) against a live Postgres, in a throwaway database.

Covers the confirmed semantics end to end: the round trip (export → wipe →
import → compare, with image bytes, trash stamps, subtasks, dependencies and
a series), the empty-instance refusal, the version check, up-front row
validation with its report, and the transactional rollback when a reference
dangles. Same gate and scratch-database pattern as ``test_app_pg.py``
(RUN_PG_CONTRACT).
"""

import asyncio
import os
import uuid

import pytest
from sqlalchemy import text

from test_app_pg import _client_app, _dispose, scratch_url  # noqa: F401  (fixture re-export)

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")


async def _wipe() -> None:
    """Hard-delete every imported table's rows; the seeded default user stays."""
    from db import get_engine

    engine = get_engine()
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE categories, projects, recurrence_rules, tasks, notes, links, "
                "task_dependencies, habits, habit_entries CASCADE"
            )
        )


def test_roundtrip_restore(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                category = (
                    await client.post("/api/categories", json={"name": "Home", "color": "#4f46e5"})
                ).json()
                project = (
                    await client.post(
                        "/api/projects",
                        json={"name": "Renovation", "category_id": category["id"]},
                    )
                ).json()
                image_bytes = b"\x89PNG\r\n\x1a\nfake-png-bytes"
                response = await client.put(
                    f"/api/projects/{project['id']}/image",
                    content=image_bytes,
                    headers={"content-type": "image/png"},
                )
                assert response.status_code == 200

                blocker = (
                    await client.post("/api/tasks", json={"title": "Blocker", "status": "todo"})
                ).json()
                task = (
                    await client.post(
                        "/api/tasks",
                        json={
                            "title": "Paint wall",
                            "project_id": project["id"],
                            "category_id": category["id"],
                            "status": "in_progress",
                            "duration_minutes": 90,
                            "scheduled_at": "2026-03-15T10:00:00Z",
                        },
                    )
                ).json()
                subtask = (
                    await client.post(
                        f"/api/tasks/{task['id']}/subtasks", json={"title": "Buy paint"}
                    )
                ).json()
                response = await client.post(
                    f"/api/tasks/{task['id']}/dependencies", json={"blocked_by_id": blocker["id"]}
                )
                assert response.status_code in (200, 201)
                template = (
                    await client.post("/api/tasks", json={"title": "Weekly review"})
                ).json()
                response = await client.put(
                    f"/api/tasks/{template['id']}/recurrence",
                    json={"rrule": "FREQ=WEEKLY;BYDAY=MO", "start_date": "2026-01-05"},
                )
                assert response.status_code == 200
                note = (
                    await client.post(
                        f"/api/tasks/{task['id']}/notes", json={"body": "progress note"}
                    )
                ).json()
                link = (
                    await client.post(
                        "/api/links",
                        json={"url": "https://example.com", "task_id": task["id"], "title": "Docs"},
                    )
                ).json()
                habit = (
                    await client.post(
                        "/api/habits", json={"name": "Stretch", "rrule": "FREQ=DAILY"}
                    )
                ).json()
                response = await client.post(
                    f"/api/habits/{habit['id']}/entries",
                    json={"entry_date": "2026-03-01", "status": "done"},
                )
                assert response.status_code == 201
                trashed = (
                    await client.post("/api/tasks", json={"title": "Old idea"})
                ).json()
                response = await client.delete(f"/api/tasks/{trashed['id']}")
                assert response.status_code == 204

                export = (await client.get("/api/export")).json()
                assert export["version"] == 1
                # blocker, task, subtask, template, its spawned instance, trashed
                assert len(export["tasks"]) == 6
                assert export["projects"][0]["image_base64"] is not None

                await _wipe()
                assert (await client.get("/api/tasks")).json() == []

                response = await client.post("/api/import", json=export)
                assert response.status_code == 201, response.text
                counts = response.json()
                assert counts == {
                    "categories": 1,
                    "projects": 1,
                    "tasks": 6,
                    "notes": 1,
                    "links": 1,
                    "task_dependencies": 1,
                    "recurrence_rules": 1,
                    "habits": 1,
                    "habit_entries": 1,
                }

                # Everything is back, ids included.
                restored = (await client.get(f"/api/tasks/{task['id']}")).json()
                assert restored["title"] == "Paint wall"
                assert restored["duration_minutes"] == 90
                assert restored["project_id"] == project["id"]
                # blocked_by carries the blocker's title for the badge, not its id
                assert restored["blocked_by"] == ["Blocker"]
                response = await client.get(f"/api/tasks/{task['id']}/subtasks")
                assert [s["id"] for s in response.json()] == [subtask["id"]]
                response = await client.get(f"/api/tasks/{task['id']}/notes")
                assert [n["id"] for n in response.json()] == [note["id"]]
                assert (await client.get(f"/api/tasks/{template['id']}")).status_code == 200

                # The image round-trips byte-exact.
                response = await client.get(f"/api/projects/{project['id']}/image")
                assert response.status_code == 200
                assert response.content == image_bytes
                assert response.headers["content-type"] == "image/png"

                # Trash is restored 1:1: the stamp survives, the row stays hidden.
                response = await client.get(f"/api/tasks/{trashed['id']}")
                assert response.status_code == 404
                trash = (await client.get("/api/trash")).json()
                assert [item["id"] for item in trash] == [trashed["id"]]
                assert trash[0]["deleted_at"] is not None

                # A second export matches the first (modulo the timestamp).
                re_export = (await client.get("/api/export")).json()
                for key in (
                    "categories",
                    "projects",
                    "tasks",
                    "notes",
                    "links",
                    "task_dependencies",
                    "recurrence_rules",
                    "habits",
                    "habit_entries",
                ):
                    assert re_export[key] == export[key], key
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_import_refuses_non_empty_instance(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                await client.post("/api/tasks", json={"title": "Existing"})
                response = await client.post(
                    "/api/import", json={"version": 1, "tasks": []}
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "instance_not_empty"
                # Nothing was touched.
                assert len((await client.get("/api/tasks")).json()) == 1
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_import_rejects_unknown_version(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                response = await client.post("/api/import", json={"version": 99, "tasks": []})
                assert response.status_code == 400
                assert response.json()["detail"] == "unsupported_version"
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_import_reports_invalid_rows_and_imports_nothing(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                payload = {
                    "version": 1,
                    "tasks": [
                        {"title": "ok"},
                        {"description": "no title"},  # title is required
                        {"title": "x" * 301},  # too long
                    ],
                    "projects": [{"name": "P", "image_base64": "!!!not-base64!!!"}],
                }
                response = await client.post("/api/import", json=payload)
                assert response.status_code == 400
                detail = response.json()["detail"]
                assert detail.startswith("invalid_export: ")
                assert "tasks[1].title" in detail
                assert "tasks[2].title" in detail
                assert "projects[0].image_base64" in detail
                # Transactional: not even the valid row was inserted.
                assert (await client.get("/api/tasks")).json() == []
                assert (await client.get("/api/projects")).json() == []
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_import_rolls_back_on_dangling_reference(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                # A note pointing at a task that is not in the backup: rows
                # validate, the foreign key refuses at flush, everything rolls back.
                payload = {
                    "version": 1,
                    "tasks": [{"id": str(uuid.uuid4()), "title": "Lonely"}],
                    "notes": [{"task_id": str(uuid.uuid4()), "body": "dangling"}],
                }
                response = await client.post("/api/import", json=payload)
                assert response.status_code == 400
                assert response.json()["detail"].startswith("invalid_export: ")
                assert (await client.get("/api/tasks")).json() == []
                assert (await client.get("/api/trash")).json() == []

                # A subtask whose parent is missing fails up front, same guarantee.
                payload = {
                    "version": 1,
                    "tasks": [{"id": str(uuid.uuid4()), "title": "Orphan", "parent_id": str(uuid.uuid4())}],
                }
                response = await client.post("/api/import", json=payload)
                assert response.status_code == 400
                assert "unresolvable parent references" in response.json()["detail"]
                assert (await client.get("/api/tasks")).json() == []
        finally:
            await _dispose()

    asyncio.run(scenario())
