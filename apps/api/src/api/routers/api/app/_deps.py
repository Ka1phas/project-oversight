"""Shared dependencies for the app's data routes (private module: never a route itself).

``current_user`` is the multi-user seam: every query scopes to the user it returns.
Phase 1 returns the seeded default user; phase 4 swaps this function's body to resolve
the gateway identity headers, and no router changes.
"""

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from db import get_session_maker
from db.accessors import users as user_accessors
from db.models.users import User


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with get_session_maker()() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def get_current_user(session: SessionDep) -> User:
    user = await user_accessors.get_default_user(session)
    if user is None:
        # The migration seeds the default user; a missing row means the database was
        # never migrated, which is a server-side fault, not a caller error.
        raise HTTPException(status_code=503, detail="default_user_missing")
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]
