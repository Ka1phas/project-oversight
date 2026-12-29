"""``/api/search``: substring search across tasks, projects and notes (phase 2.5 R5).

Plain case-insensitive substring match (ILIKE with escaped wildcards), no
full-text index. Series templates stay hidden like in every list; their
instances carry the same title and are found instead.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict

from db.accessors import notes as note_accessors
from db.accessors import projects as project_accessors
from db.accessors import tasks as task_accessors

from ._deps import CurrentUserDep, SessionDep

router = APIRouter(tags=["search"])


class TaskSearchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    status: str
    project_id: UUID | None


class ProjectSearchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    status: str


class NoteSearchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    body: str
    project_id: UUID | None
    task_id: UUID | None


class SearchOut(BaseModel):
    tasks: list[TaskSearchOut]
    projects: list[ProjectSearchOut]
    notes: list[NoteSearchOut]


@router.get("", operation_id="search", summary="Search tasks, projects and notes")
async def search(
    session: SessionDep,
    user: CurrentUserDep,
    q: Annotated[str, Query(min_length=1, max_length=200)],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> SearchOut:
    tasks = await task_accessors.search_tasks(session, user.id, q, limit=limit)
    projects = await project_accessors.search_projects(session, user.id, q, limit=limit)
    notes = await note_accessors.search_notes(session, user.id, q, limit=limit)
    return SearchOut(
        tasks=[TaskSearchOut.model_validate(row) for row in tasks],
        projects=[ProjectSearchOut.model_validate(row) for row in projects],
        notes=[NoteSearchOut.model_validate(row) for row in notes],
    )
