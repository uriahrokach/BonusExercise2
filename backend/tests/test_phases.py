import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.storage import Storage
from helpers import (
    ALGEBRA,
    COURSES,
    PDF,
    FakeGoogle,
    join,
    run_worker,
    sign_in_as,
    start_upload,
    upload,
)

PHASES = "/api/v1/phases"


@pytest.fixture
def phase(client: TestClient, course: str, settings: Settings, storage: Storage) -> str:
    """A phase made from one Hebrew PDF, waiting for Noa's review."""
    return f"{PHASES}/{create_phase(client, course, settings, storage)['id']}"


def create_phase(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> dict:
    upload(client, course, "week4.pdf", PDF)
    run_worker(settings, storage)
    response = client.post(f"{course}/phases", json={"note": " Focus on proofs "})
    assert response.status_code == 201
    run_worker(settings, storage)
    return client.get(f"{course}/phases").json()[-1]


def test_new_material_becomes_an_outline(
    client: TestClient, course: str, settings: Settings, storage: Storage
) -> None:
    phase = create_phase(client, course, settings, storage)

    assert (phase["number"], phase["status"]) == (1, "review")
    assert phase["note"] == "Focus on proofs"
    [unit] = phase["outline"]["units"]
    assert unit["title"] == "week4.pdf"
    assert [lesson["goal"] for lesson in unit["lessons"]] == ["Page 1", "Page 2"]
    assert phase["progress"]["cost_usd"] == 0.1


def test_only_new_readable_files_go_into_a_phase(
    client: TestClient, course: str, settings: Settings, storage: Storage, phase: str
) -> None:
    client.post(f"{phase}/approve")
    run_worker(settings, storage)
    start_upload(client, course, "unfinished.txt", 5)
    upload(client, course, "broken.pdf", b"not a pdf")
    run_worker(settings, storage)
    assert client.post(f"{course}/phases", json={"note": ""}).status_code == 409

    second = create_phase(client, course, settings, storage)
    assert second["number"] == 2
    materials = client.get(f"{course}/materials").json()
    used = [item["filename"] for item in materials if item["phase_id"] == second["id"]]
    assert used == ["week4.pdf"]


def test_only_one_draft_at_a_time(
    client: TestClient, course: str, settings: Settings, storage: Storage, phase: str
) -> None:
    upload(client, course, "more.txt", b"more")
    run_worker(settings, storage)

    assert client.post(f"{course}/phases", json={"note": ""}).status_code == 409


def test_outline_can_be_edited_until_it_is_approved(
    client: TestClient, course: str, phase: str
) -> None:
    [before] = client.get(f"{course}/phases").json()
    outline = before["outline"]
    outline["units"][0]["title"] = "ערכים עצמיים"
    outline["units"][0]["lessons"][0]["concept_tags"] = ["eigenvalue"]
    edit = {"outline": outline, "note": "More exercises"}

    assert client.put(f"{phase}/outline", json=edit).status_code == 200
    [after] = client.get(f"{course}/phases").json()
    assert after["outline"] == outline
    assert after["note"] == "More exercises"

    assert client.post(f"{phase}/approve").json()["status"] == "building"
    assert client.put(f"{phase}/outline", json=edit).status_code == 409
    assert client.post(f"{phase}/approve").status_code == 409
    assert client.delete(phase).status_code == 409


def test_invalid_outlines_are_rejected(
    client: TestClient, course: str, phase: str
) -> None:
    [current] = client.get(f"{course}/phases").json()
    [unit] = current["outline"]["units"]
    for units in (
        [],
        [unit | {"lessons": []}],
        [unit | {"title": " "}],
        [unit | {"lessons": [unit["lessons"][0] | {"source_chunk_ids": []}]}],
    ):
        edit = {"outline": {"units": units}, "note": ""}
        assert client.put(f"{phase}/outline", json=edit).status_code == 422


def test_outline_cannot_use_passages_from_another_course(
    client: TestClient,
    google: FakeGoogle,
    settings: Settings,
    storage: Storage,
    phase: str,
) -> None:
    sign_in_as(client, google, "dan")
    other = f"{COURSES}/{client.post(COURSES, json=ALGEBRA).json()['id']}"
    other_phase = create_phase(client, other, settings, storage)

    sign_in_as(client, google, "noa")
    edit = {"outline": other_phase["outline"], "note": ""}
    assert client.put(f"{phase}/outline", json=edit).status_code == 422


def test_discarding_a_phase_frees_its_files(
    client: TestClient, course: str, phase: str
) -> None:
    [material] = client.get(f"{course}/materials").json()
    address = f"/api/v1/materials/{material['id']}"
    assert client.delete(address).status_code == 409

    assert client.delete(phase).status_code == 204
    assert client.get(f"{course}/phases").json() == []
    assert client.get(f"{course}/materials").json()[0]["phase_id"] is None
    assert client.delete(address).status_code == 204


def test_only_the_owner_can_see_and_change_phases(
    client: TestClient, google: FakeGoogle, course: str, phase: str
) -> None:
    itai = join(client, google, course, "itai")
    client.patch(f"{course}/members/{itai}", json={"role": "editor"})

    for name, status in (("itai", 403), ("dan", 404)):
        sign_in_as(client, google, name)
        assert client.get(f"{course}/phases").status_code == status
        assert client.post(f"{course}/phases", json={"note": ""}).status_code == status
        assert client.post(f"{phase}/approve").status_code == status
        assert client.delete(phase).status_code == status
