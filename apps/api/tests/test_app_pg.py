"""The app's data routes against a live Postgres, in a throwaway database.

Runs under the same gate as the other contract suites — ``RUN_PG_CONTRACT=1`` plus a
reachable ``DATABASE_URL`` (the role needs CREATEDB); skipped otherwise. Each test gets
its own scratch database, migrated to ``heads`` (which also seeds the default user), and
dropped again on the way out, so a running stack's tables are never touched.

Each scenario runs in one ``asyncio.run`` loop and disposes the global engine on the way
out: the engine is a process-wide singleton bound to the loop that first used it, and
pytest gives every test a fresh loop.
"""

import asyncio
import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import env.db
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")

REPO_ROOT = Path(__file__).resolve().parents[3]
DB_PROJECT = REPO_ROOT / "packages" / "py" / "db"


async def _admin(statement: str) -> None:
    engine = create_async_engine(env.db.env.async_database_url, isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as connection:
            await connection.execute(text(statement))
    finally:
        await engine.dispose()


@pytest.fixture
def scratch_url(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """A throwaway database, migrated to heads, dropped on the way out."""
    name = f"api_app_{uuid.uuid4().hex[:12]}"
    asyncio.run(_admin(f'CREATE DATABASE "{name}"'))
    url = make_url(env.db.env.async_database_url).set(database=name).render_as_string(hide_password=False)
    monkeypatch.setattr(env.db.env, "database_url", url)
    config = Config(str(DB_PROJECT / "alembic.ini"))
    config.set_main_option("script_location", str(DB_PROJECT / "src" / "db" / "migrations"))
    config.set_main_option("prepend_sys_path", str(DB_PROJECT / "src"))
    command.upgrade(config, "heads")
    try:
        yield url
    finally:
        monkeypatch.undo()
        asyncio.run(_admin(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


def _client_app():
    """The app under test; imported here so conftest has disabled telemetry first."""
    from conftest import build_app

    return build_app()


async def _dispose() -> None:
    from db import dispose_engine

    await dispose_engine()


def test_me_returns_the_seeded_default_user(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                response = await client.get("/api/me")
                assert response.status_code == 200
                body = response.json()
                assert body["id"] == "00000000-0000-4000-8000-000000000001"
                assert body["locale"] == "en"
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_project_task_lifecycle(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                category = (
                    await client.post("/api/categories", json={"name": "Home", "color": "#22c55e"})
                ).json()
                project = (
                    await client.post(
                        "/api/projects",
                        json={"name": "Kitchen", "category_id": category["id"]},
                    )
                ).json()
                task = (
                    await client.post(
                        "/api/tasks",
                        json={"title": "Buy tiles", "project_id": project["id"], "status": "todo"},
                    )
                ).json()
                assert task["position"] == 1.0  # appended at the bottom of the column

                # A second task in the same column stacks below the first.
                second = (
                    await client.post(
                        "/api/tasks",
                        json={"title": "Measure walls", "project_id": project["id"], "status": "todo"},
                    )
                ).json()
                assert second["position"] == 2.0

                # Filters.
                response = await client.get("/api/tasks", params={"project_id": project["id"]})
                assert len(response.json()) == 2
                response = await client.get("/api/tasks", params={"status": "backlog"})
                assert response.json() == []

                # Kanban move.
                response = await client.patch(
                    f"/api/tasks/{task['id']}/position",
                    json={"status": "in_progress", "position": 0.5},
                )
                assert response.status_code == 200
                assert response.json()["status"] == "in_progress"

                # Completing sets completed_at; reopening clears it.
                response = await client.patch(f"/api/tasks/{task['id']}", json={"status": "done"})
                assert response.json()["completed_at"] is not None
                response = await client.patch(f"/api/tasks/{task['id']}", json={"status": "todo"})
                assert response.json()["completed_at"] is None

                # Deleting the project moves the whole package to the trash (issue #13).
                response = await client.delete(f"/api/projects/{project['id']}")
                assert response.status_code == 204
                response = await client.get(f"/api/tasks/{task['id']}")
                assert response.status_code == 404
                # Restore brings the package back.
                response = await client.post(f"/api/trash/project/{project['id']}/restore")
                assert response.status_code == 204
                response = await client.get(f"/api/tasks/{task['id']}")
                assert response.status_code == 200
                assert response.json()["project_id"] == project["id"]
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_notes_and_links(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                task = (await client.post("/api/tasks", json={"title": "Write spec"})).json()

                note = (
                    await client.post(f"/api/tasks/{task['id']}/notes", json={"body": "Draft done"})
                ).json()
                response = await client.get(f"/api/tasks/{task['id']}/notes")
                assert [n["id"] for n in response.json()] == [note["id"]]

                response = await client.patch(f"/api/notes/{note['id']}", json={"body": "Draft reviewed"})
                assert response.json()["body"] == "Draft reviewed"

                link = (
                    await client.post(
                        "/api/links",
                        json={"url": "https://example.com/spec", "title": "Spec guide", "task_id": task["id"]},
                    )
                ).json()
                response = await client.get("/api/links", params={"task_id": task["id"]})
                assert [lnk["id"] for lnk in response.json()] == [link["id"]]

                # Deleting the task hides its links too (issue #13); restore brings them back.
                await client.delete(f"/api/tasks/{task['id']}")
                response = await client.get("/api/links")
                assert response.json() == []
                response = await client.post(f"/api/trash/task/{task['id']}/restore")
                assert response.status_code == 204
                response = await client.get("/api/links")
                assert response.json()[0]["task_id"] == task["id"]

                await client.delete(f"/api/notes/{note['id']}")
                response = await client.get("/api/notes")
                assert response.json() == []
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_calendar_range(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                in_range = (
                    await client.post(
                        "/api/tasks",
                        json={"title": "Dentist", "scheduled_at": "2026-01-15T09:00:00Z"},
                    )
                ).json()
                due_soon = (
                    await client.post("/api/tasks", json={"title": "Taxes", "due_date": "2026-01-31"})
                ).json()
                await client.post("/api/tasks", json={"title": "Later", "due_date": "2026-03-01"})
                await client.post("/api/tasks", json={"title": "Unscheduled"})

                response = await client.get(
                    "/api/calendar", params={"from": "2026-01-01", "to": "2026-01-31"}
                )
                assert response.status_code == 200
                titles = {t["title"] for t in response.json()}
                assert titles == {"Dentist", "Taxes"}
                assert in_range["title"] == "Dentist" and due_soon["title"] == "Taxes"
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_error_codes(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        missing = "00000000-0000-4000-8000-000000000099"
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                response = await client.get(f"/api/projects/{missing}")
                assert response.status_code == 404
                assert response.json()["detail"] == "project_not_found"

                response = await client.post(
                    "/api/tasks", json={"title": "bad ref", "project_id": missing}
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "project_not_found"

                response = await client.post("/api/tasks", json={"title": "x", "status": "bogus"})
                assert response.status_code == 422

                response = await client.patch(f"/api/tasks/{missing}/position", json={"status": "todo", "position": 1.0})
                assert response.status_code == 404
                assert response.json()["detail"] == "task_not_found"
        finally:
            await _dispose()

    asyncio.run(scenario())
