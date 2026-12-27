"""``/api/links``: knowledge-source links attached to a project or a task."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from db.accessors import links as link_accessors
from db.accessors import projects as project_accessors
from db.accessors import tasks as task_accessors
from db.models.links import Link

from ._deps import CurrentUserDep, SessionDep

router = APIRouter(tags=["links"])


class LinkCreate(BaseModel):
    url: str = Field(min_length=1, max_length=2000)
    project_id: UUID | None = None
    task_id: UUID | None = None
    title: str | None = Field(default=None, max_length=300)
    note: str | None = None


class LinkPatch(BaseModel):
    url: str | None = Field(default=None, min_length=1, max_length=2000)
    project_id: UUID | None = None
    task_id: UUID | None = None
    title: str | None = Field(default=None, max_length=300)
    note: str | None = None


class LinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID | None
    task_id: UUID | None
    url: str
    title: str | None
    note: str | None
    created_at: datetime


async def _check_parents(
    session: SessionDep, user: CurrentUserDep, project_id: UUID | None, task_id: UUID | None
) -> None:
    if project_id is not None and await project_accessors.get_project(session, user.id, project_id) is None:
        raise HTTPException(status_code=400, detail="project_not_found")
    if task_id is not None and await task_accessors.get_task(session, user.id, task_id) is None:
        raise HTTPException(status_code=400, detail="task_not_found")


@router.get("", operation_id="list_links", summary="List links, optionally by parent")
async def list_links(
    session: SessionDep,
    user: CurrentUserDep,
    project_id: UUID | None = None,
    task_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[LinkOut]:
    rows = await link_accessors.list_links(
        session, user.id, project_id=project_id, task_id=task_id, limit=limit, offset=offset
    )
    return [LinkOut.model_validate(row) for row in rows]


@router.post("", operation_id="create_link", status_code=201, summary="Attach a knowledge source")
async def create_link(payload: LinkCreate, session: SessionDep, user: CurrentUserDep) -> LinkOut:
    await _check_parents(session, user, payload.project_id, payload.task_id)
    link = Link(owner_id=user.id, **payload.model_dump())
    return LinkOut.model_validate(await link_accessors.insert(session, link))


@router.patch("/{link_id}", operation_id="update_link", summary="Update a link")
async def update_link(link_id: UUID, payload: LinkPatch, session: SessionDep, user: CurrentUserDep) -> LinkOut:
    link = await link_accessors.get_link(session, user.id, link_id)
    if link is None:
        raise HTTPException(status_code=404, detail="link_not_found")
    await _check_parents(session, user, payload.project_id, payload.task_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(link, key, value)
    return LinkOut.model_validate(await link_accessors.save(session, link))


@router.delete("/{link_id}", operation_id="delete_link", status_code=204, summary="Delete a link")
async def delete_link(link_id: UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    link = await link_accessors.get_link(session, user.id, link_id)
    if link is None:
        raise HTTPException(status_code=404, detail="link_not_found")
    await link_accessors.delete(session, link)
    return Response(status_code=204)
