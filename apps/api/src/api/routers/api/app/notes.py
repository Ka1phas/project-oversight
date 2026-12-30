"""``/api/notes``: note listing (by parent), patch and delete.

Creation happens under the parent: ``POST /api/projects/{id}/notes`` and
``POST /api/tasks/{id}/notes``.
"""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from db.accessors import notes as note_accessors
from db.models.notes import Note

from ._deps import CurrentUserDep, SessionDep

router = APIRouter(tags=["notes"])


class NotePatch(BaseModel):
    body: str | None = Field(default=None, min_length=1)


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID | None
    task_id: UUID | None
    body: str
    created_at: datetime
    updated_at: datetime


@router.get("", operation_id="list_notes", summary="List notes, optionally by parent")
async def list_notes(
    session: SessionDep,
    user: CurrentUserDep,
    project_id: UUID | None = None,
    task_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[NoteOut]:
    rows = await note_accessors.list_notes(
        session, user.id, project_id=project_id, task_id=task_id, limit=limit, offset=offset
    )
    return [NoteOut.model_validate(row) for row in rows]


@router.patch("/{note_id}", operation_id="update_note", summary="Edit a note")
async def update_note(note_id: UUID, payload: NotePatch, session: SessionDep, user: CurrentUserDep) -> NoteOut:
    note = await note_accessors.get_note(session, user.id, note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="note_not_found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(note, key, value)
    return NoteOut.model_validate(await note_accessors.save(session, note))


@router.delete("/{note_id}", operation_id="delete_note", status_code=204, summary="Move a note to the trash")
async def delete_note(note_id: UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    # Soft delete (issue #13): the note is stamped and hides; restore brings it back.
    note = await note_accessors.get_note(session, user.id, note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="note_not_found")
    await note_accessors.delete(session, note)
    return Response(status_code=204)
