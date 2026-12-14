from urllib.parse import urlencode

import httpx2
from pydantic import BaseModel

from app.config import Settings

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


class GoogleProfile(BaseModel):
    sub: str
    email: str
    email_verified: bool
    name: str
    picture: str | None = None


def build_login_url(settings: Settings, state: str) -> str:
    query = {
        "client_id": settings.google_client_id,
        "redirect_uri": get_redirect_uri(settings),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return f"{AUTHORIZE_URL}?{urlencode(query)}"


async def fetch_profile(
    client: httpx2.AsyncClient, settings: Settings, code: str
) -> GoogleProfile:
    token_response = await client.post(
        TOKEN_URL,
        data={
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret.get_secret_value(),
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": get_redirect_uri(settings),
        },
    )
    token_response.raise_for_status()
    access_token = token_response.json()["access_token"]

    profile_response = await client.get(
        USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}
    )
    profile_response.raise_for_status()
    return GoogleProfile.model_validate_json(profile_response.content)


def get_redirect_uri(settings: Settings) -> str:
    return f"{settings.app_url}/api/v1/auth/oauth/google/callback"
