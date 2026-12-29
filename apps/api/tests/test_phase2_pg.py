"""Phase 2 against a live Postgres: recurrence spawning and habit check-ins.

Same gate and scratch-database pattern as ``test_app_pg.py`` (RUN_PG_CONTRACT).
"""

import asyncio
import os
from datetime import date, timedelta

import pytest

from test_app_pg import _client_app, _dispose, scratch_url  # noqa: F401  (fixture re-export)

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")


def test_recurring_task_spawns_next_instance_on_complete(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                # A weekly-Monday series starting 2026-01-05 (a Monday).
                task = (await client.post("/api/tasks", json={"title": "Trash"})).json()
                response = await client.put(
                    f"/api/tasks/{task['id']}/recurrence",
                    json={"rrule": "FREQ=WEEKLY;BYDAY=MO", "start_date": "2026-01-05"},
                )
                assert response.status_code == 200, response.text
                body = response.json()
                first = body["spawned"]
                assert first is not None
                assert first["scheduled_at"].startswith("2026-01-05")
                assert first["recurrence_parent_id"] == task["id"]
                assert first["status"] == "todo"
                # The template is parked in backlog and hidden from default lists.
                assert body["task"]["status"] == "backlog"
                assert body["task"]["recurrence_rule_id"] == body["rule"]["id"]

                response = await client.get("/api/tasks")
                titles = [t["title"] for t in response.json()]
                assert titles == ["Trash"]  # only the instance, not the template
                response = await client.get("/api/tasks", params={"include_templates": True})
                assert len(response.json()) == 2

                # Completing the instance spawns the next Monday.
                response = await client.post(f"/api/tasks/{first['id']}/complete")
                assert response.status_code == 200
                completed = response.json()
                assert completed["task"]["status"] == "done"
                assert completed["task"]["completed_at"] is not None
                second = completed["spawned"]
                assert second is not None
                assert second["scheduled_at"].startswith("2026-01-12")
                assert second["recurrence_parent_id"] == task["id"]

                # Completing a one-off task spawns nothing.
                solo = (await client.post("/api/tasks", json={"title": "One-off"})).json()
                response = await client.post(f"/api/tasks/{solo['id']}/complete")
                assert response.json()["spawned"] is None
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_recurrence_count_and_clear(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                task = (await client.post("/api/tasks", json={"title": "Limited"})).json()
                response = await client.put(
                    f"/api/tasks/{task['id']}/recurrence",
                    json={"rrule": "FREQ=DAILY", "start_date": "2026-01-01", "count": 2},
                )
                first = response.json()["spawned"]
                assert first["scheduled_at"].startswith("2026-01-01")

                # First complete spawns day 2; second complete exhausts the count.
                response = await client.post(f"/api/tasks/{first['id']}/complete")
                second = response.json()["spawned"]
                assert second is not None and second["scheduled_at"].startswith("2026-01-02")
                response = await client.post(f"/api/tasks/{second['id']}/complete")
                assert response.json()["spawned"] is None

                # Clearing recurrence keeps instances as one-off tasks.
                response = await client.delete(f"/api/tasks/{task['id']}/recurrence")
                assert response.status_code == 204
                response = await client.get("/api/tasks", params={"include_templates": True})
                remaining = response.json()
                assert all(t["recurrence_rule_id"] is None for t in remaining)
                assert all(t["recurrence_parent_id"] is None for t in remaining)

                # Invalid rules are refused.
                response = await client.put(
                    f"/api/tasks/{task['id']}/recurrence",
                    json={"rrule": "BOGUS", "start_date": "2026-01-01"},
                )
                assert response.status_code == 400
                assert response.json()["detail"] == "invalid_rrule"
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_habit_check_in_and_stats(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/habits",
                    json={"name": "Read", "rrule": "FREQ=DAILY", "color": "#22c55e"},
                )
                assert response.status_code == 201
                habit = response.json()

                today = date.today()
                # Three consecutive done days ending today.
                for offset in (2, 1, 0):
                    day = (today - timedelta(days=offset)).isoformat()
                    response = await client.post(
                        f"/api/habits/{habit['id']}/entries",
                        json={"entry_date": day, "status": "done"},
                    )
                    assert response.status_code == 201

                # Re-checking the same day updates instead of duplicating.
                response = await client.post(
                    f"/api/habits/{habit['id']}/entries",
                    json={"entry_date": today.isoformat(), "status": "skipped"},
                )
                assert response.status_code == 201
                response = await client.get(f"/api/habits/{habit['id']}/entries")
                assert len(response.json()) == 3
                assert [e["status"] for e in response.json()].count("skipped") == 1

                # Stats: today is skipped, so the current streak ends yesterday (2 days).
                response = await client.get(f"/api/habits/{habit['id']}/stats")
                stats = response.json()
                assert stats["current_streak"] == 2
                assert stats["longest_streak"] == 2
                assert stats["done_last_30_days"] == 2
                assert stats["total_entries"] == 3

                # Archive hides the habit from the default list; delete cascades entries.
                response = await client.patch(f"/api/habits/{habit['id']}", json={"archived": True})
                assert response.json()["archived_at"] is not None
                response = await client.get("/api/habits")
                assert response.json() == []
                response = await client.get("/api/habits", params={"include_archived": True})
                assert len(response.json()) == 1

                response = await client.delete(f"/api/habits/{habit['id']}")
                assert response.status_code == 204
                response = await client.get("/api/habits", params={"include_archived": True})
                assert response.json() == []
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_habit_entry_delete_and_owner_scope(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                habit = (
                    await client.post("/api/habits", json={"name": "Stretch", "rrule": "FREQ=DAILY"})
                ).json()
                entry = (
                    await client.post(
                        f"/api/habits/{habit['id']}/entries",
                        json={"entry_date": date.today().isoformat(), "status": "done"},
                    )
                ).json()

                response = await client.delete(f"/api/habit-entries/{entry['id']}")
                assert response.status_code == 204
                response = await client.get(f"/api/habits/{habit['id']}/entries")
                assert response.json() == []

                response = await client.delete(f"/api/habit-entries/{entry['id']}")
                assert response.status_code == 404
                assert response.json()["detail"] == "entry_not_found"
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_habit_edit_name_and_schedule(scratch_url: str) -> None:
    """Phase 2.5 R1: PATCH edits name/schedule; history untouched; due follows the new rule."""

    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/habits", json={"name": "Lesen", "rrule": "FREQ=WEEKLY;BYDAY=MO"}
                )
                assert response.status_code == 201
                habit = response.json()

                # A check-in before the edit is history and must survive it.
                today = date.today()
                response = await client.post(
                    f"/api/habits/{habit['id']}/entries",
                    json={"entry_date": today.isoformat(), "status": "done"},
                )
                assert response.status_code == 201

                # Edit name and rhythm.
                response = await client.patch(
                    f"/api/habits/{habit['id']}",
                    json={"name": "Lesen täglich", "rrule": "FREQ=DAILY"},
                )
                assert response.status_code == 200
                assert response.json()["name"] == "Lesen täglich"
                assert response.json()["rrule"] == "FREQ=DAILY"

                # Invalid rules are refused and change nothing.
                response = await client.patch(f"/api/habits/{habit['id']}", json={"rrule": "BOGUS"})
                assert response.status_code == 400
                assert response.json()["detail"] == "invalid_rrule"
                response = await client.get(f"/api/habits/{habit['id']}")
                assert response.json()["rrule"] == "FREQ=DAILY"

                # History untouched by the schedule change.
                response = await client.get(f"/api/habits/{habit['id']}/stats")
                assert response.json()["total_entries"] == 1

                # The new rule drives due computation: daily occurs today.
                response = await client.get(
                    "/api/today", params={"date": today.isoformat(), "utc_offset": 0}
                )
                assert response.status_code == 200
                due_ids = [item["habit"]["id"] for item in response.json()["habits"]]
                assert habit["id"] in due_ids
        finally:
            await _dispose()

    asyncio.run(scenario())
