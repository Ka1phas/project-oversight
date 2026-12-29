"""Phase 2.5 R5 against a live Postgres: substring search across tasks, projects, notes.

Same gate and scratch-database pattern as ``test_app_pg.py`` (RUN_PG_CONTRACT).
"""

import asyncio
import os

import pytest

from test_app_pg import _client_app, _dispose, scratch_url  # noqa: F401  (fixture re-export)

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")


def test_search_finds_tasks_projects_and_notes(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                project = (
                    await client.post(
                        "/api/projects",
                        json={"name": "Kitchen renovation", "description": "Tiles and paint"},
                    )
                ).json()
                task = (
                    await client.post(
                        "/api/tasks",
                        json={
                            "title": "Buy tiles",
                            "description": "At the hardware store",
                            "project_id": project["id"],
                        },
                    )
                ).json()
                await client.post(
                    f"/api/tasks/{task['id']}/notes", json={"body": "Paint color decided"}
                )
                # Non-matching rows must never appear.
                await client.post("/api/tasks", json={"title": "Water the plants"})

                # Title match, case-insensitive; project matches via description.
                response = await client.get("/api/search", params={"q": "TILES"})
                assert response.status_code == 200
                result = response.json()
                assert [t["title"] for t in result["tasks"]] == ["Buy tiles"]
                assert [p["name"] for p in result["projects"]] == ["Kitchen renovation"]
                assert result["notes"] == []

                # Task description match.
                response = await client.get("/api/search", params={"q": "hardware"})
                assert [t["title"] for t in response.json()["tasks"]] == ["Buy tiles"]

                # Note body match.
                response = await client.get("/api/search", params={"q": "paint color"})
                result = response.json()
                assert result["tasks"] == []
                assert result["projects"] == []
                assert [n["body"] for n in result["notes"]] == ["Paint color decided"]
                assert result["notes"][0]["task_id"] == task["id"]

                # No match anywhere.
                response = await client.get("/api/search", params={"q": "zzz-no-such-thing"})
                assert response.json() == {"tasks": [], "projects": [], "notes": []}

                # Wildcards are escaped: a bare % matches only a literal percent sign.
                response = await client.get("/api/search", params={"q": "%"})
                assert response.json() == {"tasks": [], "projects": [], "notes": []}

                # Series templates stay hidden; the instance (same title) is found.
                series = (
                    await client.post("/api/tasks", json={"title": "Series task"})
                ).json()
                response = await client.put(
                    f"/api/tasks/{series['id']}/recurrence",
                    json={"rrule": "FREQ=DAILY", "start_date": "2026-01-01"},
                )
                assert response.status_code in (200, 201)
                response = await client.get("/api/search", params={"q": "Series task"})
                assert [t["title"] for t in response.json()["tasks"]] == ["Series task"]

                # An empty query is refused.
                response = await client.get("/api/search", params={"q": ""})
                assert response.status_code == 422
        finally:
            await _dispose()

    asyncio.run(scenario())
