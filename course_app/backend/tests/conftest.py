from collections.abc import AsyncGenerator, Iterator
from pathlib import Path

import httpx2
import pytest
import yaml
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from testcontainers.community.postgres import PostgresContainer
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy

from app.api.deps import get_http_client
from app.config import Settings
from app.main import create_app
from app.storage import Storage
from helpers import ALGEBRA, COURSES, FakeGoogle, run_sql, sign_in_as

COMPOSE_FILE = Path(__file__).parents[2] / "docker-compose.yml"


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


@pytest.fixture(scope="session")
def s3_endpoint_url() -> Iterator[str]:
    compose = yaml.safe_load(COMPOSE_FILE.read_text())
    container = (
        DockerContainer(compose["services"]["minio"]["image"])
        .with_command("server /data")
        .with_exposed_ports(9000)
        .waiting_for(HttpWaitStrategy(9000, "/minio/health/live"))
    )
    with container:
        host = container.get_container_host_ip()
        yield f"http://{host}:{container.get_exposed_port(9000)}"


@pytest.fixture
def settings(database_url: str, s3_endpoint_url: str) -> Settings:
    return Settings(
        database_url=database_url,
        s3_endpoint_url=s3_endpoint_url,
        app_url="http://localhost:5173",
        google_client_id="client-id",
        google_client_secret=SecretStr("client-secret"),
    )


@pytest.fixture
def storage(settings: Settings) -> Storage:
    storage = Storage(settings)
    storage.create_bucket_if_missing()
    return storage


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


@pytest.fixture
def app(settings: Settings, google: FakeGoogle) -> FastAPI:
    app = create_app(settings)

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


@pytest.fixture
def course(client: TestClient, google: FakeGoogle) -> str:
    """A course owned by Noa, who is left signed in. Returns its address."""
    sign_in_as(client, google, "noa")
    return f"{COURSES}/{client.post(COURSES, json=ALGEBRA).json()['id']}"
