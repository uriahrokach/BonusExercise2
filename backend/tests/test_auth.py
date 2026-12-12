from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient

from helpers import CALLBACK, LOGIN, FakeGoogle, run_sql, sign_in, start_login

LOGIN_FAILED = "http://localhost:5173/login?failed=true&next=%2F"


def test_login_redirects_to_google(client: TestClient) -> None:
    response = client.get(LOGIN)

    url = urlsplit(response.headers["location"])
    query = parse_qs(url.query)
    assert response.status_code == 302
    assert url.netloc == "accounts.google.com"
    assert query["client_id"] == ["client-id"]
    assert query["redirect_uri"] == [f"http://localhost:5173{CALLBACK}"]


def test_signing_in_creates_a_user_and_a_session(
    client: TestClient, google: FakeGoogle
) -> None:
    response = sign_in(client)

    assert response.headers["location"] == "http://localhost:5173/"
    assert "HttpOnly" in response.headers["set-cookie"]
    assert google.token_request["client_secret"] == ["client-secret"]
    me = client.get("/api/v1/me").json()
    assert me["email"] == "noa@example.com"
    assert me["display_name"] == "Noa"


def test_signing_in_again_keeps_the_user_when_the_email_changes(
    client: TestClient, google: FakeGoogle
) -> None:
    sign_in(client)
    first = client.get("/api/v1/me").json()
    google.profile["email"] = "noa.new@example.com"
    sign_in(client)
    second = client.get("/api/v1/me").json()

    assert second["id"] == first["id"]
    assert second["email"] == "noa.new@example.com"


def test_callback_rejects_a_state_from_another_browser(client: TestClient) -> None:
    start_login(client)
    response = client.get(CALLBACK, params={"code": "code", "state": "forged"})

    assert response.headers["location"] == LOGIN_FAILED
    assert client.get("/api/v1/me").status_code == 401


def test_login_returns_to_the_page_it_started_from(client: TestClient) -> None:
    state = start_login(client, next_path="/join/abc")
    response = client.get(CALLBACK, params={"code": "code", "state": state})

    assert response.headers["location"] == "http://localhost:5173/join/abc"


def test_login_rejects_a_next_address_on_another_site(client: TestClient) -> None:
    for address in ("https://evil.example", "@evil.example", ".evil.example"):
        assert client.get(LOGIN, params={"next": address}).status_code == 422


def test_callback_rejects_a_missing_state(client: TestClient) -> None:
    response = client.get(CALLBACK, params={"code": "code"})

    assert response.headers["location"] == LOGIN_FAILED


def test_cancelling_on_google_returns_to_login(client: TestClient) -> None:
    state = start_login(client)
    response = client.get(CALLBACK, params={"error": "access_denied", "state": state})

    assert response.headers["location"] == LOGIN_FAILED


def test_google_error_returns_to_login(client: TestClient, google: FakeGoogle) -> None:
    google.token_status = 400

    assert sign_in(client).headers["location"] == LOGIN_FAILED


def test_unverified_email_is_rejected(client: TestClient, google: FakeGoogle) -> None:
    google.profile["email_verified"] = False

    assert sign_in(client).headers["location"] == LOGIN_FAILED
    assert client.get("/api/v1/me").status_code == 401


def test_logout_ends_the_session_on_the_server(client: TestClient) -> None:
    sign_in(client)
    token = client.cookies["session"]

    assert client.post("/api/v1/auth/logout").status_code == 204
    client.cookies.set("session", token)
    assert client.get("/api/v1/me").status_code == 401


def test_expired_session_is_rejected(client: TestClient, database_url: str) -> None:
    sign_in(client)
    run_sql(database_url, "UPDATE sessions SET expires_at = now()")

    assert client.get("/api/v1/me").status_code == 401
