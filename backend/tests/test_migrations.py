from alembic import command
from alembic.config import Config


def test_migrations_match_the_models(database_url: str) -> None:
    command.check(Config("alembic.ini"))
