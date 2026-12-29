"""``DELETE /api/habit-entries/{entry_id}``: remove a single check-in."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Response

from db.accessors import habit_entries as entry_accessors
from db.accessors import habits as habit_accessors

from .._deps import CurrentUserDep, SessionDep

router = APIRouter(tags=["habit-entries"])


@router.delete("/{entry_id}", operation_id="delete_habit_entry", status_code=204, summary="Delete a check-in")
async def delete_habit_entry(entry_id: UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    entry = await entry_accessors.get_entry(session, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="entry_not_found")
    # Owner check goes through the habit: entries themselves carry no owner_id.
    habit = await habit_accessors.get_habit(session, user.id, entry.habit_id)
    if habit is None:
        raise HTTPException(status_code=404, detail="entry_not_found")
    await entry_accessors.delete(session, entry)
    return Response(status_code=204)
