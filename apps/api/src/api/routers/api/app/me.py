"""``GET /api/me``: the user the current requests act as."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from ._deps import CurrentUserDep

router = APIRouter(tags=["me"])


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str | None
    display_name: str
    locale: str
    created_at: datetime


@router.get("", operation_id="get_me", summary="The user current requests act as")
async def get_me(user: CurrentUserDep) -> UserOut:
    return UserOut.model_validate(user)
