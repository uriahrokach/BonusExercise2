import asyncio
from urllib.parse import parse_qs, urlsplit

import httpx2
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.domain.google import TOKEN_URL

LOGIN = "/api/v1/auth/oauth/google"
CALLBACK = "/api/v1/auth/oauth/google/callback"
COURSES = "/api/v1/courses"
ALGEBRA = {"title": "Linear Algebra 1", "language": "he"}


class FakeGoogle:
    """Stands in for Google's servers; tests change the profile it returns."""

    def __init__(self) -> None:
        self.token_status = 200
        self.token_request: dict[str, list[str]] = {}
        self.profile = {
            "sub": "google-noa",
            "email": "noa@example.com",
            "email_verified": True,
            "name": "Noa",
            "picture": "https://example.com/noa.png",
        }

    def respond(self, request: httpx2.Request) -> httpx2.Response:
        if str(request.url) == TOKEN_URL:
            self.token_request = parse_qs(request.content.decode())
            return httpx2.Response(self.token_status, json={"access_token": "token"})
        assert request.headers["Authorization"] == "Bearer token"
        return httpx2.Response(200, json=self.profile)


def run_sql(database_url: str, statement: str) -> None:
    async def run() -> None:
        engine = create_async_engine(database_url)
        async with engine.begin() as connection:
            await connection.execute(text(statement))
        await engine.dispose()

    asyncio.run(run())


def start_login(client: TestClient, next_path: str = "/") -> str:
    location = client.get(LOGIN, params={"next": next_path}).headers["location"]
    return parse_qs(urlsplit(location).query)["state"][0]


def sign_in(client: TestClient) -> httpx2.Response:
    state = start_login(client)
    return client.get(CALLBACK, params={"code": "code", "state": state})


def sign_in_as(client: TestClient, google: FakeGoogle, name: str) -> str:
    """Switch the client to another user, created on first use. Returns their ID."""
    google.profile |= {
        "sub": f"google-{name}",
        "email": f"{name}@example.com",
        "name": name,
    }
    sign_in(client)
    return client.get("/api/v1/me").json()["id"]


def join(client: TestClient, google: FakeGoogle, course: str, name: str) -> str:
    """Have someone join through a new invite link, then sign Noa back in."""
    token = client.post(f"{course}/invites").json()["token"]
    user_id = sign_in_as(client, google, name)
    assert client.post(f"/api/v1/invites/{token}/accept").status_code == 200
    sign_in_as(client, google, "noa")
    return user_id
