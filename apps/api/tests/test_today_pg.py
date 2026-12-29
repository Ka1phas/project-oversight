"""The aggregated today view against a live Postgres (RUN_PG_CONTRACT gate)."""

import asyncio
import os
from datetime import date, timedelta

import pytest

from test_app_pg import _client_app, _dispose, scratch_url  # noqa: F401  (fixture re-export)

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")

WEEKDAY_CODES = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]  # Monday-first


def test_today_groups_tasks_and_habits(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        # Habits start implicitly at their creation day, so the view is queried
        # for the real today; weekday rules are built from today's actual weekday.
        today = date.today()
        day = today.isoformat()
        yesterday = (today - timedelta(days=1)).isoformat()
        tomorrow = (today + timedelta(days=1)).isoformat()
        today_code = WEEKDAY_CODES[today.weekday()]
        other_code = WEEKDAY_CODES[(today - timedelta(days=1)).weekday()]

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                # Tasks in every category plus exclusions.
                await client.post("/api/tasks", json={"title": "Overdue", "due_date": yesterday})
                await client.post("/api/tasks", json={"title": "Due today", "due_date": day})
                await client.post(
                    "/api/tasks", json={"title": "Scheduled today", "scheduled_at": f"{day}T09:00:00Z"}
                )
                await client.post(
                    "/api/tasks", json={"title": "Scheduled tomorrow", "scheduled_at": f"{tomorrow}T09:00:00Z"}
                )
                done = (
                    await client.post("/api/tasks", json={"title": "Already done", "due_date": day})
                ).json()
                await client.patch(f"/api/tasks/{done['id']}", json={"status": "done"})
                # A series template with a due date must not show up. Its start
                # date is another day so the spawned instance is not due today either.
                template = (
                    await client.post("/api/tasks", json={"title": "Template", "due_date": day})
                ).json()
                await client.put(
                    f"/api/tasks/{template['id']}/recurrence",
                    json={"rrule": "FREQ=DAILY", "start_date": (today - timedelta(days=10)).isoformat()},
                )
                # Unrelated task.
                await client.post(
                    "/api/tasks", json={"title": "Someday", "due_date": (today + timedelta(days=30)).isoformat()}
                )

                # Habits: daily (due), weekly on today's weekday (due), weekly on
                # yesterday's weekday (not due), archived daily (excluded).
                daily = (
                    await client.post("/api/habits", json={"name": "Daily", "rrule": "FREQ=DAILY"})
                ).json()
                weekday_habit = (
                    await client.post(
                        "/api/habits", json={"name": "This weekday", "rrule": f"FREQ=WEEKLY;BYDAY={today_code}"}
                    )
                ).json()
                await client.post(
                    "/api/habits", json={"name": "Other weekday", "rrule": f"FREQ=WEEKLY;BYDAY={other_code}"}
                )
                archived = (
                    await client.post("/api/habits", json={"name": "Archived", "rrule": "FREQ=DAILY"})
                ).json()
                await client.patch(f"/api/habits/{archived['id']}", json={"archived": True})
                await client.post(
                    f"/api/habits/{daily['id']}/entries",
                    json={"entry_date": day, "status": "done"},
                )

                response = await client.get("/api/today", params={"date": day, "utc_offset": 0})
                assert response.status_code == 200, response.text
                body = response.json()

                assert [t["title"] for t in body["overdue"]] == ["Overdue"]
                assert [t["title"] for t in body["scheduled_today"]] == ["Scheduled today"]
                assert [t["title"] for t in body["due_today"]] == ["Due today"]
                # No series template leaks into any group.
                all_tasks = body["overdue"] + body["scheduled_today"] + body["due_today"]
                assert all(t["recurrence_rule_id"] is None for t in all_tasks)
                assert all(t["title"] != "Template" for t in all_tasks)
                habit_names = [h["habit"]["name"] for h in body["habits"]]
                assert sorted(habit_names) == ["Daily", "This weekday"]
                daily_today = next(h for h in body["habits"] if h["habit"]["id"] == daily["id"])
                assert daily_today["entry"]["status"] == "done"
                weekday_today = next(h for h in body["habits"] if h["habit"]["id"] == weekday_habit["id"])
                assert weekday_today["entry"] is None
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_all_day_scheduling_uses_the_local_day(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                # All-day planning for March 15 in UTC+1: local midnight is 23:00Z on the 14th.
                all_day = (
                    await client.post(
                        "/api/tasks",
                        json={
                            "title": "All day",
                            "scheduled_at": "2026-03-14T23:00:00Z",
                            "scheduled_all_day": True,
                        },
                    )
                ).json()
                assert all_day["scheduled_all_day"] is True
                # A timed planning on the same day for comparison.
                await client.post(
                    "/api/tasks",
                    json={"title": "Timed", "scheduled_at": "2026-03-15T13:00:00Z", "scheduled_all_day": False},
                )

                # Today view, Berlin offset (-60): both belong to March 15 local.
                response = await client.get(
                    "/api/today", params={"date": "2026-03-15", "utc_offset": -60}
                )
                titles = [t["title"] for t in response.json()["scheduled_today"]]
                assert sorted(titles) == ["All day", "Timed"]
                # ...and not to March 14 local.
                response = await client.get(
                    "/api/today", params={"date": "2026-03-14", "utc_offset": -60}
                )
                assert response.json()["scheduled_today"] == []

                # Calendar with the same offset finds both on March 15.
                response = await client.get(
                    "/api/calendar",
                    params={"from": "2026-03-15", "to": "2026-03-15", "utc_offset": -60},
                )
                titles = [t["title"] for t in response.json()]
                assert sorted(titles) == ["All day", "Timed"]
        finally:
            await _dispose()

    asyncio.run(scenario())


def test_today_respects_the_client_utc_offset(scratch_url: str) -> None:
    async def scenario() -> None:
        import httpx

        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=_client_app()), base_url="http://test"
            ) as client:
                # 23:30 UTC on the 10th is already the 11th in UTC+1 (offset -60).
                await client.post(
                    "/api/tasks",
                    json={"title": "Late evening", "scheduled_at": "2026-03-10T23:30:00Z"},
                )

                response = await client.get(
                    "/api/today", params={"date": "2026-03-10", "utc_offset": -60}
                )
                titles = [t["title"] for t in response.json()["scheduled_today"]]
                assert "Late evening" not in titles

                response = await client.get(
                    "/api/today", params={"date": "2026-03-11", "utc_offset": -60}
                )
                titles = [t["title"] for t in response.json()["scheduled_today"]]
                assert titles == ["Late evening"]

                # With offset 0 the same task belongs to the 10th.
                response = await client.get(
                    "/api/today", params={"date": "2026-03-10", "utc_offset": 0}
                )
                titles = [t["title"] for t in response.json()["scheduled_today"]]
                assert titles == ["Late evening"]
        finally:
            await _dispose()

    asyncio.run(scenario())
