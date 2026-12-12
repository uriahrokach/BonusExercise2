from collections.abc import AsyncGenerator
from typing import Annotated

import httpx2
from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyCookie

from app.config import Settings
from app.db.models import User
from app.db.session import SessionDep
from app.domain.sessions import find_session_user

SESSION_COOKIE = "session"


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


async def get_http_client() -> AsyncGenerator[httpx2.AsyncClient]:
    async with httpx2.AsyncClient() as client:
        yield client


SettingsDep = Annotated[Settings, Depends(get_settings)]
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
