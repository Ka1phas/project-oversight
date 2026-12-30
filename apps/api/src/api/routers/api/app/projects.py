"""``/api/projects``: project CRUD, a project's notes, and its image (phase 2.5 R10)."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from db.accessors import categories as category_accessors
from db.accessors import notes as note_accessors
from db.accessors import projects as project_accessors
from db.models.notes import Note
from db.models.projects import Project

from ._deps import CurrentUserDep, SessionDep

router = APIRouter(tags=["projects"])

ProjectStatus = Literal["active", "on_hold", "completed", "archived"]


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    status: ProjectStatus = "active"
    category_id: UUID | None = None
    color: str | None = Field(default=None, max_length=7)
    position: float = 0.0


class ProjectPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: ProjectStatus | None = None
    category_id: UUID | None = None
    color: str | None = Field(default=None, max_length=7)
    position: float | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    status: ProjectStatus
    category_id: UUID | None
    color: str | None
    position: float
    has_image: bool
    created_at: datetime
    updated_at: datetime


class NoteCreate(BaseModel):
    body: str = Field(min_length=1)


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID | None
    task_id: UUID | None
    body: str
    created_at: datetime
    updated_at: datetime


async def _owned_project(session: SessionDep, user: CurrentUserDep, project_id: UUID) -> Project:
    project = await project_accessors.get_project(session, user.id, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="project_not_found")
    return project


async def _check_category(session: SessionDep, user: CurrentUserDep, category_id: UUID | None) -> None:
    if category_id is not None and await category_accessors.get_category(session, user.id, category_id) is None:
        raise HTTPException(status_code=400, detail="category_not_found")


@router.get("", operation_id="list_projects", summary="List projects, newest ordering first")
async def list_projects(
    session: SessionDep,
    user: CurrentUserDep,
    status: ProjectStatus | None = None,
    category_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ProjectOut]:
    rows = await project_accessors.list_projects(
        session, user.id, status=status, category_id=category_id, limit=limit, offset=offset
    )
    return [ProjectOut.model_validate(row) for row in rows]


@router.post("", operation_id="create_project", status_code=201, summary="Create a project")
async def create_project(payload: ProjectCreate, session: SessionDep, user: CurrentUserDep) -> ProjectOut:
    await _check_category(session, user, payload.category_id)
    project = Project(owner_id=user.id, **payload.model_dump())
    return ProjectOut.model_validate(await project_accessors.insert(session, project))


@router.get("/{project_id}", operation_id="get_project", summary="Get one project")
async def get_project(project_id: UUID, session: SessionDep, user: CurrentUserDep) -> ProjectOut:
    return ProjectOut.model_validate(await _owned_project(session, user, project_id))


@router.patch("/{project_id}", operation_id="update_project", summary="Update a project")
async def update_project(
    project_id: UUID, payload: ProjectPatch, session: SessionDep, user: CurrentUserDep
) -> ProjectOut:
    project = await _owned_project(session, user, project_id)
    await _check_category(session, user, payload.category_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(project, key, value)
    return ProjectOut.model_validate(await project_accessors.save(session, project))


@router.delete("/{project_id}", operation_id="delete_project", status_code=204, summary="Move a project to the trash")
async def delete_project(project_id: UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    # Soft delete (issue #13): the project is stamped and hides with its whole
    # package (tasks, notes, links hide via the parent chain). Restore brings
    # everything back; the 30-day purge hard-deletes the package.
    await project_accessors.delete(session, await _owned_project(session, user, project_id))
    return Response(status_code=204)


@router.get("/{project_id}/notes", operation_id="list_project_notes", summary="A project's notes")
async def list_project_notes(project_id: UUID, session: SessionDep, user: CurrentUserDep) -> list[NoteOut]:
    await _owned_project(session, user, project_id)
    rows = await note_accessors.list_notes(session, user.id, project_id=project_id)
    return [NoteOut.model_validate(row) for row in rows]


@router.post("/{project_id}/notes", operation_id="create_project_note", status_code=201, summary="Comment on a project")
async def create_project_note(
    project_id: UUID, payload: NoteCreate, session: SessionDep, user: CurrentUserDep
) -> NoteOut:
    await _owned_project(session, user, project_id)
    note = Note(owner_id=user.id, project_id=project_id, body=payload.body)
    return NoteOut.model_validate(await note_accessors.insert(session, note))


# Phase 2.5 R10: the project image. Bytes never appear in JSON responses — they
# are uploaded raw, served raw, and exported base64-encoded.
ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


@router.put("/{project_id}/image", operation_id="upload_project_image", summary="Upload or replace a project's image")
async def upload_project_image(
    project_id: UUID, request: Request, session: SessionDep, user: CurrentUserDep
) -> ProjectOut:
    project = await _owned_project(session, user, project_id)
    mime = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if mime not in ALLOWED_IMAGE_MIMES:
        raise HTTPException(status_code=400, detail="unsupported_image_type")
    body = await request.body()
    if len(body) == 0:
        raise HTTPException(status_code=400, detail="empty_image")
    if len(body) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="image_too_large")
    project.image = body
    project.image_mime = mime
    return ProjectOut.model_validate(await project_accessors.save(session, project))


@router.get("/{project_id}/image", operation_id="get_project_image", summary="A project's image bytes")
async def get_project_image(project_id: UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    project = await _owned_project(session, user, project_id)
    if project.image is None or project.image_mime is None:
        raise HTTPException(status_code=404, detail="image_not_found")
    return Response(
        content=project.image,
        media_type=project.image_mime,
        headers={"Cache-Control": "private, max-age=3600"},
    )


@router.delete("/{project_id}/image", operation_id="delete_project_image", status_code=204, summary="Remove a project's image")
async def delete_project_image(project_id: UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    project = await _owned_project(session, user, project_id)
    project.image = None
    project.image_mime = None
    await project_accessors.save(session, project)
    return Response(status_code=204)
