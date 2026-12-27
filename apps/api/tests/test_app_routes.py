"""The app's data routes are discovered and documented, without touching a database.

The engine is created lazily, so building the app and reading its OpenAPI spec never
connects; these run in the default suite. The request-level behavior lives in
``test_app_pg.py`` behind the live-Postgres gate.
"""

from env.telemetry import env as telemetry_env

telemetry_env.telemetry_enabled = False

from fastapi.testclient import TestClient  # noqa: E402

from conftest import build_app  # noqa: E402

EXPECTED_PATHS = {
    "/api/me",
    "/api/projects",
    "/api/projects/{project_id}",
    "/api/projects/{project_id}/notes",
    "/api/categories",
    "/api/categories/{category_id}",
    "/api/tasks",
    "/api/tasks/{task_id}",
    "/api/tasks/{task_id}/position",
    "/api/tasks/{task_id}/notes",
    "/api/notes",
    "/api/notes/{note_id}",
    "/api/links",
    "/api/links/{link_id}",
    "/api/calendar",
}


def test_app_data_routes_appear_in_openapi() -> None:
    client = TestClient(build_app())
    spec = client.get("/openapi.json").json()
    missing = EXPECTED_PATHS - set(spec["paths"])
    assert not missing, f"routes missing from the OpenAPI spec: {sorted(missing)}"


def test_app_data_routes_carry_operation_ids() -> None:
    """The generated TypeScript client names its calls after these."""
    client = TestClient(build_app())
    spec = client.get("/openapi.json").json()
    operation_ids = {
        operation["operationId"]
        for path in spec["paths"].values()
        for operation in path.values()
        if isinstance(operation, dict) and "operationId" in operation
    }
    for expected in ("list_projects", "create_task", "move_task", "get_calendar", "get_me"):
        assert expected in operation_ids
