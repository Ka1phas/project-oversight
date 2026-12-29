"""``GET /api/recurrence-rules/{rule_id}``: read a series rule."""

from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from db.accessors import recurrence_rules as rule_accessors

from .._deps import CurrentUserDep, SessionDep

router = APIRouter(tags=["recurrence-rules"])


class RecurrenceRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    rrule: str
    start_date: date
    end_date: date | None
    count: int | None
    created_at: datetime


@router.get("/{rule_id}", operation_id="get_recurrence_rule", summary="Get a series rule")
async def get_recurrence_rule(rule_id: UUID, session: SessionDep, user: CurrentUserDep) -> RecurrenceRuleOut:
    rule = await rule_accessors.get_rule(session, user.id, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="rule_not_found")
    return RecurrenceRuleOut.model_validate(rule)
