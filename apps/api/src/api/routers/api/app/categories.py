"""``/api/categories``: category CRUD."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from db.accessors import categories as category_accessors
from db.models.categories import Category

from ._deps import CurrentUserDep, SessionDep

router = APIRouter(tags=["categories"])


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    color: str = Field(default="#6b7280", max_length=7)


class CategoryPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    color: str | None = Field(default=None, max_length=7)


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    color: str
    created_at: datetime


async def _owned_category(session: SessionDep, user: CurrentUserDep, category_id: UUID) -> Category:
    category = await category_accessors.get_category(session, user.id, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="category_not_found")
    return category


@router.get("", operation_id="list_categories", summary="List categories")
async def list_categories(
    session: SessionDep,
    user: CurrentUserDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[CategoryOut]:
    rows = await category_accessors.list_categories(session, user.id, limit=limit, offset=offset)
    return [CategoryOut.model_validate(row) for row in rows]


@router.post("", operation_id="create_category", status_code=201, summary="Create a category")
async def create_category(payload: CategoryCreate, session: SessionDep, user: CurrentUserDep) -> CategoryOut:
    category = Category(owner_id=user.id, **payload.model_dump())
    return CategoryOut.model_validate(await category_accessors.insert(session, category))


@router.get("/{category_id}", operation_id="get_category", summary="Get one category")
async def get_category(category_id: UUID, session: SessionDep, user: CurrentUserDep) -> CategoryOut:
    return CategoryOut.model_validate(await _owned_category(session, user, category_id))


@router.patch("/{category_id}", operation_id="update_category", summary="Update a category")
async def update_category(
    category_id: UUID, payload: CategoryPatch, session: SessionDep, user: CurrentUserDep
) -> CategoryOut:
    category = await _owned_category(session, user, category_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(category, key, value)
    return CategoryOut.model_validate(await category_accessors.save(session, category))


@router.delete("/{category_id}", operation_id="delete_category", status_code=204, summary="Delete a category")
async def delete_category(category_id: UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    # Projects and tasks referencing it keep existing; their category reference is
    # ON DELETE SET NULL.
    await category_accessors.delete(session, await _owned_category(session, user, category_id))
    return Response(status_code=204)
