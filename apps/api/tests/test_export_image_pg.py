"""Phase 2.5 batch C against a live Postgres: data export and project images.

Same gate and scratch-database pattern as ``test_app_pg.py`` (RUN_PG_CONTRACT).
"""

import asyncio
import base64
import os

import pytest

from test_app_pg import _client_app, _dispose, scratch_url  # noqa: F401  (fixture re-export)

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def test_project_image_lifecycle(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                project = (
                    await client.post("/api/projects", json={"name": "Foto-Projekt"})
                ).json()
                assert project["has_image"] is False

                # No image yet.
                response = await client.get(f"/api/projects/{project['id']}/image")
                assert response.status_code == 404
                assert response.json()["detail"] == "image_not_found"

                # Upload raw bytes with an allowed content type.
                response = await client.put(
                    f"/api/projects/{project['id']}/image",
                    content=PNG_BYTES,
                    headers={"content-type": "image/png"},
                )
                assert response.status_code == 200
                assert response.json()["has_image"] is True

                # Served back byte-identical with the stored mime type.
                response = await client.get(f"/api/projects/{project['id']}/image")
                assert response.status_code == 200
                assert response.headers["content-type"] == "image/png"
                assert response.content == PNG_BYTES
                assert "max-age" in response.headers["cache-control"]

                # The list payload carries only the flag, never the bytes.
                response = await client.get("/api/projects")
                listed = response.json()[0]
                assert listed["has_image"] is True
                assert "image" not in listed

                # Unsupported types, empty bodies and oversized uploads are refused.
                response = await client.put(
                    f"/api/projects/{project['id']}/image",
                    content=b"hello",
                    headers={"content-type": "text/plain"},
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "unsupported_image_type"
                response = await client.put(
                    f"/api/projects/{project['id']}/image",
                    content=b"",
                    headers={"content-type": "image/png"},
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "empty_image"
                response = await client.put(
                    f"/api/projects/{project['id']}/image",
                    content=b"\x00" * (5 * 1024 * 1024 + 1),
                    headers={"content-type": "image/png"},
                )
                assert response.status_code == 413
                assert response.json()["detail"] == "image_too_large"

                # Delete removes the image.
                response = await client.delete(f"/api/projects/{project['id']}/image")
                assert response.status_code == 204
                response = await client.get(f"/api/projects/{project['id']}/image")
                assert response.status_code == 404
                response = await client.get(f"/api/projects/{project['id']}")
                assert response.json()["has_image"] is False
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_export_contains_all_user_data(scratch_url: str) -> None:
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
                await client.put(
                    f"/api/projects/{project['id']}/image",
                    content=PNG_BYTES,
                    headers={"content-type": "image/png"},
                )
                task = (
                    await client.post(
                        "/api/tasks", json={"title": "Buy tiles", "project_id": project["id"]}
                    )
                ).json()
                await client.post(f"/api/tasks/{task['id']}/notes", json={"body": "Progress note"})
                await client.post(
                    "/api/links", json={"url": "https://example.com", "task_id": task["id"]}
                )
                # A series template must be exported too.
                series = (await client.post("/api/tasks", json={"title": "Series"})).json()
                await client.put(
                    f"/api/tasks/{series['id']}/recurrence",
                    json={"rrule": "FREQ=DAILY", "start_date": "2026-01-01"},
                )
                habit = (
                    await client.post("/api/habits", json={"name": "Read", "rrule": "FREQ=DAILY"})
                ).json()
                await client.post(
                    f"/api/habits/{habit['id']}/entries",
                    json={"entry_date": "2026-01-01", "status": "done"},
                )

                response = await client.get("/api/export")
                assert response.status_code == 200
                data = response.json()

                assert data["version"] == 1
                assert data["exported_at"] is not None
                assert data["user"]["id"] is not None
                assert [c["name"] for c in data["categories"]] == ["Home"]
                assert [p["name"] for p in data["projects"]] == ["Kitchen"]
                # The image travels base64-encoded so the backup is complete.
                exported = data["projects"][0]
                assert exported["image_mime"] == "image/png"
                assert base64.b64decode(exported["image_base64"]) == PNG_BYTES

                titles = [t["title"] for t in data["tasks"]]
                assert "Buy tiles" in titles
                assert "Series" in titles  # the template is included
                assert [n["body"] for n in data["notes"]] == ["Progress note"]
                assert [link["url"] for link in data["links"]] == ["https://example.com"]
                assert len(data["recurrence_rules"]) == 1
                assert [h["name"] for h in data["habits"]] == ["Read"]
                assert [e["status"] for e in data["habit_entries"]] == ["done"]
        finally:
            await _dispose()

    asyncio.run(scenario())
