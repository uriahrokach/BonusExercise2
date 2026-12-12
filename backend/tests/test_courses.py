import pytest
from fastapi.testclient import TestClient

from helpers import FakeGoogle, run_sql, sign_in, sign_in_as

COURSES = "/api/v1/courses"
ALGEBRA = {"title": "Linear Algebra 1", "language": "he"}


@pytest.fixture
def course(client: TestClient, google: FakeGoogle) -> str:
    """A course owned by Noa, who is left signed in. Returns its address."""
    sign_in_as(client, google, "noa")
    return f"{COURSES}/{client.post(COURSES, json=ALGEBRA).json()['id']}"


def join(client: TestClient, google: FakeGoogle, course: str, name: str) -> str:
    """Have someone join through a new invite link, then sign Noa back in."""
    token = client.post(f"{course}/invites").json()["token"]
    user_id = sign_in_as(client, google, name)
    assert client.post(f"/api/v1/invites/{token}/accept").status_code == 200
    sign_in_as(client, google, "noa")
    return user_id


def test_courses_require_sign_in(client: TestClient) -> None:
    assert client.get(COURSES).status_code == 401
    assert client.post(COURSES, json=ALGEBRA).status_code == 401


def test_creating_a_course_makes_you_its_owner(client: TestClient, course: str) -> None:
    [listed] = client.get(COURSES).json()

    assert listed["title"] == "Linear Algebra 1"
    assert listed["language"] == "he"
    assert listed["role"] == "owner"


def test_course_title_cannot_be_blank(client: TestClient) -> None:
    sign_in(client)

    assert client.post(COURSES, json=ALGEBRA | {"title": "  "}).status_code == 422


def test_owner_can_edit_the_course(client: TestClient, course: str) -> None:
    client.patch(course, json={"title": "אלגברה לינארית", "language": "he"})

    assert client.get(COURSES).json()[0]["title"] == "אלגברה לינארית"


def test_outsiders_cannot_tell_a_course_exists(
    client: TestClient, google: FakeGoogle, course: str
) -> None:
    sign_in_as(client, google, "dan")

    assert client.get(COURSES).json() == []
    assert client.patch(course, json=ALGEBRA).status_code == 404
    assert client.get(f"{course}/members").status_code == 404
    assert client.post(f"{course}/invites").status_code == 404


@pytest.mark.parametrize("role", ["learner", "editor"])
def test_only_the_owner_manages_the_course(
    client: TestClient, google: FakeGoogle, course: str, role: str
) -> None:
    itai = join(client, google, course, "itai")
    client.patch(f"{course}/members/{itai}", json={"role": role})
    sign_in_as(client, google, "itai")

    assert client.get(COURSES).json()[0]["role"] == role
    assert client.patch(course, json=ALGEBRA).status_code == 403
    assert client.get(f"{course}/members").status_code == 403
    assert (
        client.patch(f"{course}/members/{itai}", json={"role": "editor"}).status_code
        == 403
    )
    assert client.delete(f"{course}/members/{itai}").status_code == 403
    assert client.get(f"{course}/invites").status_code == 403
    assert client.post(f"{course}/invites").status_code == 403
    assert client.delete(f"{course}/invites").status_code == 403


def test_invite_shows_the_course_and_adds_a_learner(
    client: TestClient, google: FakeGoogle, course: str
) -> None:
    token = client.post(f"{course}/invites").json()["token"]
    sign_in_as(client, google, "itai")

    preview = client.get(f"/api/v1/invites/{token}").json()
    client.post(f"/api/v1/invites/{token}/accept")

    assert preview["title"] == "Linear Algebra 1"
    assert client.get(COURSES).json()[0]["role"] == "learner"


def test_opening_your_own_invite_keeps_you_the_owner(
    client: TestClient, course: str
) -> None:
    token = client.post(f"{course}/invites").json()["token"]
    client.post(f"/api/v1/invites/{token}/accept")

    assert [item["role"] for item in client.get(COURSES).json()] == ["owner"]


def test_replaced_cancelled_and_expired_invites_stop_working(
    client: TestClient, course: str, database_url: str
) -> None:
    def is_valid(token: str) -> bool:
        return client.post(f"/api/v1/invites/{token}/accept").status_code == 200

    replaced = client.post(f"{course}/invites").json()["token"]
    cancelled = client.post(f"{course}/invites").json()["token"]
    assert not is_valid(replaced)
    assert is_valid(cancelled)

    client.delete(f"{course}/invites")
    assert not is_valid(cancelled)
    assert client.get(f"{course}/invites").json() is None

    expired = client.post(f"{course}/invites").json()["token"]
    run_sql(database_url, "UPDATE invites SET expires_at = now()")
    assert not is_valid(expired)
    assert client.get(f"{course}/invites").json() is None


def test_removed_member_cannot_rejoin_with_the_old_link(
    client: TestClient, google: FakeGoogle, course: str
) -> None:
    itai = join(client, google, course, "itai")
    token = client.get(f"{course}/invites").json()["token"]
    assert len(client.get(f"{course}/members").json()) == 2

    assert client.delete(f"{course}/members/{itai}").status_code == 204
    assert len(client.get(f"{course}/members").json()) == 1
    sign_in_as(client, google, "itai")
    assert client.get(COURSES).json() == []
    assert client.post(f"/api/v1/invites/{token}/accept").status_code == 404


def test_member_can_leave(client: TestClient, google: FakeGoogle, course: str) -> None:
    join(client, google, course, "itai")
    sign_in_as(client, google, "itai")

    assert client.post(f"{course}/leave").status_code == 204
    assert client.get(COURSES).json() == []


def test_course_always_keeps_its_owner(
    client: TestClient, google: FakeGoogle, course: str
) -> None:
    noa = client.get("/api/v1/me").json()["id"]
    itai = join(client, google, course, "itai")

    assert client.post(f"{course}/leave").status_code == 409
    assert client.delete(f"{course}/members/{noa}").status_code == 409
    demotion = client.patch(f"{course}/members/{noa}", json={"role": "learner"})
    assert demotion.status_code == 409
    promotion = client.patch(f"{course}/members/{itai}", json={"role": "owner"})
    assert promotion.status_code == 422
