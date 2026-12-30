"""``/api/trash``: the trash list and restore (issue #13).

Soft-deleted projects, tasks and notes land here; rows stamped longer than 30
days are purged (hard-deleted with their package) when the list is read and on
API startup. Restore clears the stamp; the row — and its package — reappear.
"""

from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from db.accessors import trash as trash_accessors

from ._deps import CurrentUserDep, SessionDep

router = APIRouter(tags=["trash"])


class TrashItemOut(BaseModel):
    kind: Literal["project", "task", "note"]
    id: UUID
    title: str
    deleted_at: datetime
    expires_at: datetime


@router.get("", operation_id="list_trash", summary="List trashed items (purges expired rows first)")
async def list_trash(session: SessionDep, user: CurrentUserDep) -> list[TrashItemOut]:
    await trash_accessors.purge_expired(session)
    entries = await trash_accessors.list_trash(session, user.id)
    return [
        TrashItemOut(
            kind=entry.kind,
            id=entry.id,
            title=entry.title,
            deleted_at=entry.deleted_at,
            expires_at=entry.deleted_at + timedelta(days=trash_accessors.TRASH_RETENTION_DAYS),
        )
        for entry in entries
    ]


@router.post(
    "/{kind}/{item_id}/restore",
    operation_id="restore_trash_item",
    status_code=204,
    summary="Restore one trashed item",
)
async def restore_trash_item(
    kind: Literal["project", "task", "note"],
    item_id: UUID,
    session: SessionDep,
    user: CurrentUserDep,
) -> Response:
    restored = await trash_accessors.restore(session, user.id, kind, item_id)
    if not restored:
        raise HTTPException(status_code=404, detail="not_in_trash")
    return Response(status_code=204)
