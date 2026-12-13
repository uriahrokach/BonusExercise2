from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api import social
from app.domain.social import find_week_start
from helpers import FakeGoogle, join, sign_in_as
from test_learning import lessons, solve  # noqa: F401

FRIENDS = "/api/v1/friends"


def relations(client: TestClient, address: str) -> dict[str, str]:
    return {
        person["user_id"]: person["relation"] for person in client.get(address).json()
    }


def test_friends_are_made_by_request_and_acceptance(
    client: TestClient, google: FakeGoogle, course: str
) -> None:
    noa = client.get("/api/v1/me").json()["id"]
    itai = join(client, google, course, "itai")
    sign_in_as(client, google, "dan")
    assert client.post(FRIENDS, json={"user_id": noa}).status_code == 404

    sign_in_as(client, google, "itai")
    assert client.post(FRIENDS, json={"user_id": itai}).status_code == 404
    asked = client.post(FRIENDS, json={"user_id": noa})
    assert (asked.status_code, asked.json()["relation"]) == (201, "outgoing")
    assert relations(client, FRIENDS) == {noa: "outgoing"}

    sign_in_as(client, google, "noa")
    assert relations(client, f"{course}/people") == {itai: "incoming"}
    assert client.post(f"{FRIENDS}/{itai}/accept").json()["relation"] == "friend"
    assert relations(client, FRIENDS) == {itai: "friend"}
    assert client.post(f"{FRIENDS}/{itai}/accept").status_code == 404

    client.delete(f"{FRIENDS}/{itai}")
    assert relations(client, FRIENDS) == {}


def test_asking_someone_who_asked_you_makes_you_friends(
    client: TestClient, google: FakeGoogle, course: str
) -> None:
    noa = client.get("/api/v1/me").json()["id"]
    itai = join(client, google, course, "itai")
    sign_in_as(client, google, "itai")
    client.post(FRIENDS, json={"user_id": noa})

    sign_in_as(client, google, "noa")
    assert client.post(FRIENDS, json={"user_id": itai}).json()["relation"] == "friend"


def test_blocked_person_cannot_ask_or_see_who_blocked_them(
    client: TestClient, google: FakeGoogle, course: str
) -> None:
    noa = client.get("/api/v1/me").json()["id"]
    itai = join(client, google, course, "itai")
    sign_in_as(client, google, "itai")
    client.post(FRIENDS, json={"user_id": noa})

    sign_in_as(client, google, "noa")
    assert client.post(f"{FRIENDS}/{itai}/block").status_code == 204
    assert relations(client, f"{course}/people") == {itai: "blocked"}
    assert client.post(FRIENDS, json={"user_id": itai}).status_code == 409

    sign_in_as(client, google, "itai")
    assert relations(client, FRIENDS) == {}
    assert relations(client, f"{course}/people") == {}
    assert client.post(FRIENDS, json={"user_id": noa}).status_code == 404
    assert client.delete(f"{FRIENDS}/{noa}").status_code == 404

    sign_in_as(client, google, "noa")
    assert client.delete(f"{FRIENDS}/{itai}").status_code == 204
    assert relations(client, f"{course}/people") == {itai: "none"}


def test_friend_requests_are_limited_per_day(
    client: TestClient, google: FakeGoogle, course: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(social, "MAX_REQUESTS_PER_DAY", 1)
    itai = join(client, google, course, "itai")
    maya = join(client, google, course, "maya")

    assert client.post(FRIENDS, json={"user_id": itai}).status_code == 201
    assert client.post(FRIENDS, json={"user_id": maya}).status_code == 429


def test_leaderboard_and_feed_show_only_whom_you_may_see(
    client: TestClient,
    google: FakeGoogle,
    course: str,
    lessons: list[str],  # noqa: F811
) -> None:
    noa = client.get("/api/v1/me").json()["id"]
    solve(client, lessons[0])
    itai = join(client, google, course, "itai")
    sign_in_as(client, google, "itai")
    solve(client, lessons[0], mistakes=2)
    # Playing a finished lesson again earns nothing and isn't news.
    solve(client, lessons[0])

    sign_in_as(client, google, "noa")
    board = client.get(f"{course}/leaderboard").json()
    assert [(item["user_id"], item["xp"]) for item in board["standings"]] == [
        (noa, 70),
        (itai, 40),
    ]
    assert board["hidden"] == 0
    feed = client.get(f"{course}/feed").json()
    assert [(item["user_id"], item["is_perfect"]) for item in feed] == [
        (itai, False),
        (noa, True),
    ]

    sign_in_as(client, google, "itai")
    for visibility in ("private", "friends"):
        client.put(f"{course}/visibility", json={"visibility": visibility})
        assert client.get(f"{course}/visibility").json()["visibility"] == visibility
        sign_in_as(client, google, "noa")
        board = client.get(f"{course}/leaderboard").json()
        assert [item["user_id"] for item in board["standings"]] == [noa]
        assert board["hidden"] == 1
        assert [item["user_id"] for item in client.get(f"{course}/feed").json()] == [
            noa
        ]
        sign_in_as(client, google, "itai")

    client.post(FRIENDS, json={"user_id": noa})
    sign_in_as(client, google, "noa")
    client.post(f"{FRIENDS}/{itai}/accept")
    assert len(client.get(f"{course}/leaderboard").json()["standings"]) == 2


def test_outsiders_see_nothing_of_a_course(
    client: TestClient, google: FakeGoogle, course: str
) -> None:
    sign_in_as(client, google, "dan")
    for address in ("people", "leaderboard", "feed", "visibility"):
        assert client.get(f"{course}/{address}").status_code == 404


@pytest.mark.parametrize(
    ("today", "start"),
    [
        (date(2026, 12, 13), date(2026, 12, 13)),
        (date(2026, 12, 17), date(2026, 12, 13)),
        (date(2026, 12, 19), date(2026, 12, 13)),
    ],
)
def test_week_starts_on_sunday(today: date, start: date) -> None:
    assert find_week_start(today) == start
