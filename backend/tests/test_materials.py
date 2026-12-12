import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.storage import Storage
from helpers import (
    PDF,
    FakeGoogle,
    fake_embed,
    join,
    put_file,
    run_worker,
    sign_in_as,
    start_upload,
    upload,
)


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
