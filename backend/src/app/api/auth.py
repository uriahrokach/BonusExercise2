import logging
import secrets

import httpx2
from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse

from app.api.deps import SESSION_COOKIE, HttpClientDep, SessionTokenDep, SettingsDep
from app.config import Settings
from app.db.session import SessionDep
from app.domain.google import build_login_url, fetch_profile
from app.domain.sessions import SESSION_LIFETIME, end_session, start_session
from app.domain.users import save_google_user

STATE_COOKIE = "oauth_state"
STATE_LIFETIME_SECONDS = 600

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/oauth/google", status_code=302, response_class=RedirectResponse)
async def start_google_login(settings: SettingsDep) -> RedirectResponse:
    state = secrets.token_urlsafe(32)
    response = RedirectResponse(build_login_url(settings, state), 302)
    set_cookie(response, settings, STATE_COOKIE, state, STATE_LIFETIME_SECONDS)
    return response


@router.get("/oauth/google/callback", status_code=302, response_class=RedirectResponse)
async def finish_google_login(
    request: Request,
    db: SessionDep,
    client: HttpClientDep,
    settings: SettingsDep,
    state: str = "",
    # Missing when the user cancels on Google's page.
    code: str | None = None,
) -> RedirectResponse:
    failure = RedirectResponse(f"{settings.app_url}/login?failed=true", 302)

    # The state proves this browser started the login, not another site.
    expected_state = request.cookies.get(STATE_COOKIE)
    if not code or not state or state != expected_state:
        return failure

    try:
        profile = await fetch_profile(client, settings, code)
    except httpx2.HTTPError:
        logger.exception("Google sign-in failed")
        return failure
    if not profile.email_verified:
        return failure

    user = await save_google_user(db, profile)
    token = await start_session(db, user)
    await db.commit()

    response = RedirectResponse(settings.app_url, 302)
    lifetime = int(SESSION_LIFETIME.total_seconds())
    set_cookie(response, settings, SESSION_COOKIE, token, lifetime)
    response.delete_cookie(STATE_COOKIE)
    return response


@router.post("/logout", status_code=204)
async def logout(db: SessionDep, token: SessionTokenDep, response: Response) -> None:
    if token:
        await end_session(db, token)
        await db.commit()
    response.delete_cookie(SESSION_COOKIE)


def set_cookie(
    response: Response, settings: Settings, name: str, value: str, max_age: int
) -> None:
    response.set_cookie(
        name,
        value,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        # Local development runs on plain http.
        secure=settings.app_url.startswith("https://"),
    )
