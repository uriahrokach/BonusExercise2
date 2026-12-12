from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from testcontainers.community.postgres import PostgresContainer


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
