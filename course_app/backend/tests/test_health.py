from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health_is_ok_when_database_is_reachable(database_url: str) -> None:
    with TestClient(create_app(Settings(database_url=database_url))) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_is_503_when_database_is_down() -> None:
    unreachable = "postgresql+asyncpg://app:app@localhost:1/app"
    with TestClient(create_app(Settings(database_url=unreachable))) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 503
