from collections.abc import AsyncGenerator
from typing import Annotated
from uuid import UUID

import httpx2
from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyCookie

from app.config import Settings
from app.db.models import Membership, Role, User
from app.db.session import SessionDep
from app.domain.courses import find_membership
from app.domain.sessions import find_session_user
from app.storage import Storage

SESSION_COOKIE = "session"


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_storage(request: Request) -> Storage:
    return request.app.state.storage


async def get_http_client() -> AsyncGenerator[httpx2.AsyncClient]:
    async with httpx2.AsyncClient() as client:
        yield client


SettingsDep = Annotated[Settings, Depends(get_settings)]
StorageDep = Annotated[Storage, Depends(get_storage)]
HttpClientDep = Annotated[httpx2.AsyncClient, Depends(get_http_client)]
SessionTokenDep = Annotated[
    str | None, Depends(APIKeyCookie(name=SESSION_COOKIE, auto_error=False))
]


async def get_current_user(db: SessionDep, token: SessionTokenDep) -> User:
    user = await find_session_user(db, token) if token else None
    if not user:
        raise HTTPException(401, "Not signed in")
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


async def get_membership(
    course_id: UUID, db: SessionDep, user: CurrentUserDep
) -> Membership:
    membership = await find_membership(db, course_id, user.id)
    # Courses are private, so outsiders cannot tell whether one exists.
    if not membership:
        raise HTTPException(404, "Course not found")
    return membership


MembershipDep = Annotated[Membership, Depends(get_membership)]


async def get_owner_membership(membership: MembershipDep) -> Membership:
    if membership.role != Role.OWNER:
        raise HTTPException(403, "Only the course owner can do this")
    return membership


OwnerDep = Annotated[Membership, Depends(get_owner_membership)]


async def get_editor_membership(membership: MembershipDep) -> Membership:
    if membership.role not in (Role.OWNER, Role.EDITOR):
        raise HTTPException(403, "Only the course owner and editors can do this")
    return membership


EditorDep = Annotated[Membership, Depends(get_editor_membership)]
