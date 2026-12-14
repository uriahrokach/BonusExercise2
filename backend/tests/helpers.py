import asyncio
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx2
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

import fake_agent
from app.agent.challenge import WriteChallenge
from app.agent.lesson import WriteLesson
from app.agent.outline import ProposeOutline
from app.config import Settings
from app.db.models import EMBEDDING_DIMENSIONS, Chunk
from app.domain.challenges import process_next_challenge
from app.domain.google import TOKEN_URL
from app.domain.lessons import process_next_lesson
from app.domain.materials import process_next_material
from app.domain.phases import process_next_phase
from app.storage import CONTENT_TYPE, Storage

LOGIN = "/api/v1/auth/oauth/google"
CALLBACK = "/api/v1/auth/oauth/google/callback"
COURSES = "/api/v1/courses"
ALGEBRA = {"title": "Linear Algebra 1", "language": "he"}
PDF = (Path(__file__).parent / "files" / "hebrew.pdf").read_bytes()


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


def start_upload(client: TestClient, course: str, filename: str, size: int) -> dict:
    data = {"filename": filename, "size_bytes": size, "kind": "lecture", "week": 4}
    response = client.post(f"{course}/materials", json=data)
    assert response.status_code == 201
    return response.json()


def put_file(url: str, content: bytes) -> int:
    headers = {"Content-Type": CONTENT_TYPE}
    return httpx2.put(url, content=content, headers=headers).status_code


def upload(client: TestClient, course: str, filename: str, content: bytes) -> str:
    started = start_upload(client, course, filename, len(content))
    assert put_file(started["url"], content) == 200
    address = f"/api/v1/materials/{started['material_id']}"
    assert client.post(f"{address}/complete").status_code == 204
    return started["material_id"]


def request_phase(
    client: TestClient, course: str, replaces: str | None = None
) -> httpx2.Response:
    """Ask for lessons from all files that aren't used in another phase."""
    phases = client.get(f"{course}/phases").json()
    reused = [i for p in phases if p["id"] == replaces for i in p["material_ids"]]
    new = [
        material["id"]
        for material in client.get(f"{course}/materials").json()
        if material["status"] == "ready" and material["phase_number"] is None
    ]
    data = {"material_ids": new + reused, "replaces": replaces}
    return client.post(f"{course}/phases", json=data)


def fake_embed(text: str) -> list[float]:
    """Stands in for the real model, which is a 2.3 GB download."""
    return [float(len(text))] * EMBEDDING_DIMENSIONS


def run_worker(
    settings: Settings,
    storage: Storage,
    propose_outline: ProposeOutline = fake_agent.propose_outline,
    write_lesson: WriteLesson = fake_agent.write_lesson,
    write_challenge: WriteChallenge = fake_agent.write_challenge,
) -> list[Chunk]:
    """Process everything that is waiting, then return all stored chunks."""

    async def run() -> list[Chunk]:
        engine = create_async_engine(settings.database_url)
        async with AsyncSession(engine, expire_on_commit=False) as db:
            while await process_next_material(db, storage, fake_embed):
                pass
            while await process_next_phase(db, propose_outline):
                pass
            while await process_next_lesson(db, write_lesson):
                pass
            while await process_next_challenge(db, write_challenge):
                pass
            chunks = await db.scalars(select(Chunk).order_by(Chunk.position))
            found = list(chunks)
        await engine.dispose()
        return found

    return asyncio.run(run())


def open_phases(client: TestClient, course: str) -> None:
    """Open every published phase to learners, as the owner."""
    for phase in client.get(f"{course}/phases").json():
        if phase["status"] == "published":
            client.put(f"/api/v1/phases/{phase['id']}/open", json={"is_open": True})
