import asyncio
from collections.abc import AsyncGenerator, Iterator
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.api.deps import get_http_client
from app.config import Settings
from app.domain.google import TOKEN_URL
from app.main import create_app

LOGIN = "/api/v1/auth/oauth/google"
CALLBACK = "/api/v1/auth/oauth/google/callback"
LOGIN_FAILED = "http://localhost:5173/login?failed=true"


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


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


@pytest.fixture
def app(database_url: str, google: FakeGoogle) -> FastAPI:
    app = create_app(
        Settings(
            database_url=database_url,
            app_url="http://localhost:5173",
            google_client_id="client-id",
            google_client_secret=SecretStr("client-secret"),
        )
    )

    async def get_fake_client() -> AsyncGenerator[httpx2.AsyncClient]:
        transport = httpx2.MockTransport(google.respond)
        async with httpx2.AsyncClient(transport=transport) as client:
            yield client

    app.dependency_overrides[get_http_client] = get_fake_client
    return app


@pytest.fixture
def client(app: FastAPI, database_url: str) -> Iterator[TestClient]:
    run_sql(database_url, "TRUNCATE users CASCADE")
    with TestClient(app, follow_redirects=False) as client:
        yield client


def run_sql(database_url: str, statement: str) -> None:
    async def run() -> None:
        engine = create_async_engine(database_url)
        async with engine.begin() as connection:
            await connection.execute(text(statement))
        await engine.dispose()

    asyncio.run(run())


def start_login(client: TestClient) -> str:
    location = client.get(LOGIN).headers["location"]
    return parse_qs(urlsplit(location).query)["state"][0]


def sign_in(client: TestClient) -> httpx2.Response:
    state = start_login(client)
    return client.get(CALLBACK, params={"code": "code", "state": state})


def test_login_redirects_to_google(client: TestClient) -> None:
    response = client.get(LOGIN)

    url = urlsplit(response.headers["location"])
    query = parse_qs(url.query)
    assert response.status_code == 302
    assert url.netloc == "accounts.google.com"
    assert query["client_id"] == ["client-id"]
    assert query["redirect_uri"] == [f"http://localhost:5173{CALLBACK}"]


def test_signing_in_creates_a_user_and_a_session(
    client: TestClient, google: FakeGoogle
) -> None:
    response = sign_in(client)

    assert response.headers["location"] == "http://localhost:5173"
    assert "HttpOnly" in response.headers["set-cookie"]
    assert google.token_request["client_secret"] == ["client-secret"]
    me = client.get("/api/v1/me").json()
    assert me["email"] == "noa@example.com"
    assert me["display_name"] == "Noa"


def test_signing_in_again_keeps_the_user_when_the_email_changes(
    client: TestClient, google: FakeGoogle
) -> None:
    sign_in(client)
    first = client.get("/api/v1/me").json()
    google.profile["email"] = "noa.new@example.com"
    sign_in(client)
    second = client.get("/api/v1/me").json()

    assert second["id"] == first["id"]
    assert second["email"] == "noa.new@example.com"


def test_callback_rejects_a_state_from_another_browser(client: TestClient) -> None:
    start_login(client)
    response = client.get(CALLBACK, params={"code": "code", "state": "forged"})

    assert response.headers["location"] == LOGIN_FAILED
    assert client.get("/api/v1/me").status_code == 401


def test_callback_rejects_a_missing_state(client: TestClient) -> None:
    response = client.get(CALLBACK, params={"code": "code"})

    assert response.headers["location"] == LOGIN_FAILED


def test_cancelling_on_google_returns_to_login(client: TestClient) -> None:
    state = start_login(client)
    response = client.get(CALLBACK, params={"error": "access_denied", "state": state})

    assert response.headers["location"] == LOGIN_FAILED


def test_google_error_returns_to_login(client: TestClient, google: FakeGoogle) -> None:
    google.token_status = 400

    assert sign_in(client).headers["location"] == LOGIN_FAILED


def test_unverified_email_is_rejected(client: TestClient, google: FakeGoogle) -> None:
    google.profile["email_verified"] = False

    assert sign_in(client).headers["location"] == LOGIN_FAILED
    assert client.get("/api/v1/me").status_code == 401


def test_logout_ends_the_session_on_the_server(client: TestClient) -> None:
    sign_in(client)
    token = client.cookies["session"]

    assert client.post("/api/v1/auth/logout").status_code == 204
    client.cookies.set("session", token)
    assert client.get("/api/v1/me").status_code == 401


def test_expired_session_is_rejected(client: TestClient, database_url: str) -> None:
    sign_in(client)
    run_sql(database_url, "UPDATE sessions SET expires_at = now()")

    assert client.get("/api/v1/me").status_code == 401
