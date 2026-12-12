import asyncio
from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config import Settings
from app.db.models import EMBEDDING_DIMENSIONS, Chunk
from app.domain.materials import process_next_material
from app.storage import CONTENT_TYPE, Storage
from helpers import FakeGoogle, join, sign_in_as

PDF = (Path(__file__).parent / "files" / "hebrew.pdf").read_bytes()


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


def fake_embed(text: str) -> list[float]:
    """Stands in for the real model, which is a 2.3 GB download."""
    return [float(len(text))] * EMBEDDING_DIMENSIONS


def run_worker(settings: Settings, storage: Storage) -> list[Chunk]:
    """Process everything that is waiting, then return all stored chunks."""

    async def run() -> list[Chunk]:
        engine = create_async_engine(settings.database_url)
        async with AsyncSession(engine, expire_on_commit=False) as db:
            while await process_next_material(db, storage, fake_embed):
                pass
            chunks = await db.scalars(select(Chunk).order_by(Chunk.position))
            found = list(chunks)
        await engine.dispose()
        return found

    return asyncio.run(run())


def test_uploaded_pdf_becomes_chunks_with_page_numbers(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    material_id = upload(client, course, "week4.pdf", PDF)
    [waiting] = client.get(f"{course}/materials").json()
    chunks = run_worker(settings, storage)
    [ready] = client.get(f"{course}/materials").json()

    assert waiting["status"] == "processing"
    assert ready["status"] == "ready"
    own = [chunk for chunk in chunks if str(chunk.material_id) == material_id]
    assert [chunk.page for chunk in own] == [1, 2]
    assert "det(A − λI) = 0" in own[0].text
    assert list(own[0].embedding) == fake_embed(own[0].text)


@pytest.mark.parametrize(
    ("filename", "content", "message"),
    [("broken.pdf", b"not a pdf", "damaged"), ("empty.txt", b"  \n ", "No text found")],
)
def test_unusable_files_fail_with_a_reason(
    client: TestClient,
    course: str,
    settings: Settings,
    storage: Storage,
    filename: str,
    content: bytes,
    message: str,
) -> None:
    upload(client, course, filename, content)
    run_worker(settings, storage)

    [material] = client.get(f"{course}/materials").json()
    assert material["status"] == "failed"
    assert message in material["error"]


def test_upload_must_have_the_announced_size(
    client: TestClient, course: str, storage: Storage
) -> None:
    url = start_upload(client, course, "notes.txt", 5)["url"]

    assert put_file(url, b"much longer than announced") == 403


def test_upload_cannot_be_completed_before_the_file_arrives(
    client: TestClient, course: str, storage: Storage
) -> None:
    material_id = start_upload(client, course, "notes.txt", 5)["material_id"]

    response = client.post(f"/api/v1/materials/{material_id}/complete")
    assert response.status_code == 409


@pytest.mark.parametrize(
    "change",
    [
        {"filename": "virus.exe"},
        {"filename": "old.doc"},
        {"size_bytes": 50 * 1024 * 1024 + 1},
        {"size_bytes": 0},
        {"week": 0},
        {"kind": "other"},
    ],
)
def test_invalid_uploads_are_rejected(
    client: TestClient, course: str, change: dict
) -> None:
    data = {"filename": "a.pdf", "size_bytes": 5, "kind": "exam", "week": 1} | change

    assert client.post(f"{course}/materials", json=data).status_code == 422


def test_deleting_a_material_deletes_its_file_and_chunks(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    material_id = upload(client, course, "week4.pdf", PDF)
    run_worker(settings, storage)
    key = f"{course.rsplit('/', 1)[1]}/{material_id}"
    assert storage.exists(key)

    assert client.delete(f"/api/v1/materials/{material_id}").status_code == 204
    assert client.get(f"{course}/materials").json() == []
    assert not storage.exists(key)
    chunks = run_worker(settings, storage)
    assert all(str(chunk.material_id) != material_id for chunk in chunks)


def test_editors_can_manage_materials_but_learners_and_outsiders_cannot(
    client: TestClient, google: FakeGoogle, course: str, storage: Storage
) -> None:
    material = f"/api/v1/materials/{upload(client, course, 'a.txt', b'text')}"
    itai = join(client, google, course, "itai")

    sign_in_as(client, google, "itai")
    assert client.get(f"{course}/materials").status_code == 403
    assert client.delete(material).status_code == 403

    sign_in_as(client, google, "dan")
    assert client.get(f"{course}/materials").status_code == 404
    assert client.delete(material).status_code == 404

    sign_in_as(client, google, "noa")
    client.patch(f"{course}/members/{itai}", json={"role": "editor"})
    sign_in_as(client, google, "itai")
    assert len(client.get(f"{course}/materials").json()) == 1
    assert client.delete(material).status_code == 204
