from collections.abc import AsyncGenerator, Iterator

import httpx2
import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from testcontainers.community.postgres import PostgresContainer

from app.api.deps import get_http_client
from app.config import Settings
from app.main import create_app
from helpers import FakeGoogle, run_sql


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    with (
        PostgresContainer("pgvector/pgvector:pg17", driver="asyncpg") as postgres,
        pytest.MonkeyPatch.context() as patch,
    ):
        url = postgres.get_connection_url()
        # Alembic reads the address from Settings, which prefers the environment.
        patch.setenv("DATABASE_URL", url)
        command.upgrade(Config("alembic.ini"), "head")
        yield url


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
