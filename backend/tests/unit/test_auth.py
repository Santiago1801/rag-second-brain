"""Tests for the optional single-user authentication."""

from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from rag_brain.application.use_cases.auth import LoginUseCase
from rag_brain.domain.entities.auth import AuthCredentials
from rag_brain.domain.exceptions import (
    ConfigurationError,
    InvalidCredentialsError,
    TooManyLoginAttemptsError,
)
from rag_brain.domain.services.login_throttle import LoginThrottle
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.infrastructure.security.hmac_session_tokens import HmacSessionTokens
from rag_brain.presentation.main import create_app

USERNAME = "owner"
PASSWORD = "contraseña-segura"
ORIGIN = "http://localhost:5173"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "auth_enabled": True,
        "auth_username": USERNAME,
        "auth_password": PASSWORD,
        "cors_origins": ORIGIN,
    }
    return Settings(_env_file=None, **{**values, **overrides})


def _client(**overrides: object) -> TestClient:
    return TestClient(create_app(settings=_settings(**overrides)))


def _login(client: TestClient, username: str = USERNAME, password: str = PASSWORD):
    return client.post("/api/v1/auth/login", json={"username": username, "password": password})


# --- Configuration ---


def test_authentication_is_disabled_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    assert Settings(_env_file=None).to_auth_credentials() is None


@pytest.mark.parametrize("missing", ["auth_username", "auth_password"])
@pytest.mark.parametrize("value", ["", "   "])
def test_enabled_without_credentials_refuses_to_start(missing: str, value: str) -> None:
    with pytest.raises(ConfigurationError, match="AUTH_USERNAME and AUTH_PASSWORD"):
        create_app(settings=_settings(**{missing: value}))


def test_wildcard_cors_is_rejected_only_with_authentication() -> None:
    with pytest.raises(ConfigurationError, match="CORS_ORIGINS"):
        create_app(settings=_settings(cors_origins="*"))
    create_app(settings=_settings(cors_origins="*", auth_enabled=False))


def test_password_is_not_exposed_in_settings_or_credentials_repr() -> None:
    settings = _settings()
    assert PASSWORD not in repr(settings)
    assert PASSWORD not in repr(settings.to_auth_credentials())


# --- Throttle and use case ---


def test_throttle_blocks_after_limit_and_recovers_after_window() -> None:
    clock = FakeClock()
    throttle = LoginThrottle(max_attempts=2, window_seconds=60, clock=clock)
    throttle.register_attempt()
    throttle.register_attempt()
    with pytest.raises(TooManyLoginAttemptsError):
        throttle.register_attempt()
    clock.now += 61
    throttle.register_attempt()


def test_successful_login_resets_the_throttle() -> None:
    clock = FakeClock()
    credentials = AuthCredentials(USERNAME, PASSWORD)
    use_case = LoginUseCase(
        credentials=credentials,
        tokens=HmacSessionTokens(credentials, clock=clock),
        throttle=LoginThrottle(max_attempts=2, window_seconds=60, clock=clock),
    )
    for _ in range(3):
        with pytest.raises(InvalidCredentialsError):
            use_case.execute(USERNAME, "wrong")
        assert use_case.execute(USERNAME, PASSWORD)


# --- Tokens ---


def test_token_expires() -> None:
    clock = FakeClock()
    tokens = HmacSessionTokens(AuthCredentials(USERNAME, PASSWORD), ttl_seconds=60, clock=clock)
    token = tokens.issue()
    assert tokens.is_valid(token)
    clock.now += 60
    assert not tokens.is_valid(token)


def test_token_survives_restart_but_not_a_credential_change() -> None:
    token = HmacSessionTokens(AuthCredentials(USERNAME, PASSWORD)).issue()
    assert HmacSessionTokens(AuthCredentials(USERNAME, PASSWORD)).is_valid(token)
    assert not HmacSessionTokens(AuthCredentials(USERNAME, "other")).is_valid(token)
    assert not HmacSessionTokens(AuthCredentials("other", PASSWORD)).is_valid(token)


def test_tampered_or_malformed_tokens_are_rejected() -> None:
    tokens = HmacSessionTokens(AuthCredentials(USERNAME, PASSWORD))
    expiry, signature = tokens.issue().split(".")
    for token in (
        "",
        ".",
        "abc",
        f"{int(expiry) + 1}.{signature}",
        f"{expiry}.{'0' * len(signature)}",
        f"{expiry}.ñ",
        f"²{expiry}.{signature}",
    ):
        assert not tokens.is_valid(token)


# --- HTTP ---


def test_disabled_auth_keeps_the_api_open() -> None:
    client = _client(auth_enabled=False)
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/api/v1/auth/status").json() == {
        "auth_required": False,
        "authenticated": True,
    }
    assert _login(client).status_code == 409


def test_every_route_except_auth_requires_a_session() -> None:
    app = create_app(settings=_settings())
    client = TestClient(app)
    public = {"/api/v1/auth/status", "/api/v1/auth/login", "/api/v1/auth/logout"}
    checked = 0
    for path, operations in app.openapi()["paths"].items():
        if path in public:
            continue
        for method in operations:
            response = client.request(method, path)
            assert response.status_code == 401, f"{method} {path}"
            checked += 1
    assert checked > 20
    for path in ("/docs", "/openapi.json", "/unknown", "/api/v1/auth/login/", "//api/v1/notes"):
        assert client.get(path, follow_redirects=False).status_code == 401, path


def test_login_grants_access() -> None:
    client = _client()
    assert client.get("/api/v1/auth/status").json() == {
        "auth_required": True,
        "authenticated": False,
    }
    response = _login(client)
    assert response.status_code == 204
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/api/v1/auth/status").json()["authenticated"] is True


def test_session_cookie_is_unreadable_by_scripts_and_never_in_the_body() -> None:
    response = _login(_client())
    cookie = response.headers["set-cookie"]
    for attribute in ("HttpOnly", "SameSite=strict", "Path=/", "Max-Age=604800"):
        assert attribute in cookie
    assert "Secure" not in cookie
    assert response.content == b""


@pytest.mark.parametrize(
    ("base_url", "headers"),
    [
        ("https://notes.example.com", {}),
        ("http://notes.example.com", {"X-Forwarded-Proto": "https"}),
        ("http://notes.example.com", {"X-Forwarded-Proto": "https, http"}),
    ],
)
def test_session_cookie_is_secure_over_https(base_url: str, headers: dict[str, str]) -> None:
    client = TestClient(create_app(settings=_settings()), base_url=base_url)
    response = client.post(
        "/api/v1/auth/login",
        json={"username": USERNAME, "password": PASSWORD},
        headers=headers,
    )
    assert "Secure" in response.headers["set-cookie"]


def test_logout_removes_the_cookie_even_without_a_valid_session() -> None:
    client = _client()
    _login(client)
    response = client.post("/api/v1/auth/logout")
    assert response.status_code == 204
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert client.get("/openapi.json").status_code == 401
    assert client.post("/api/v1/auth/logout").status_code == 204


@pytest.mark.parametrize("origin", ["https://evil.example", "http://localhost:9999", "null", "", "http://[evil"])
@pytest.mark.parametrize("path", ["/api/v1/unknown", "/api/v1/auth/login", "/api/v1/auth/logout"])
def test_state_changing_requests_from_other_origins_are_rejected(origin: str, path: str) -> None:
    client = _client()
    _login(client)
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        response = client.request(method, path, headers={"Origin": origin})
        assert response.status_code == 403, method
        assert "set-cookie" not in response.headers


@pytest.mark.parametrize("origin", [ORIGIN, "http://testserver", None])
def test_state_changing_requests_from_trusted_origins_are_allowed(origin: str | None) -> None:
    client = _client()
    _login(client)
    headers = {"Origin": origin} if origin else {}
    assert client.post("/api/v1/unknown", headers=headers).status_code == 404


@pytest.mark.parametrize(
    ("username", "password"), [(USERNAME, "wrong"), ("wrong", PASSWORD), ("", "")]
)
def test_wrong_credentials_are_rejected_without_details(username: str, password: str) -> None:
    response = _login(_client(), username, password)
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid username or password."}


@pytest.mark.parametrize("cookie", ["", "invalid", "1.bad", "\xf1.\xf1", "9" * 5000 + ".x"])
def test_invalid_session_cookies_are_rejected(cookie: str) -> None:
    header = f"rag_brain_session={cookie}".encode("latin-1")
    response = _client().get("/openapi.json", headers={"Cookie": header})
    assert response.status_code == 401


def test_repeated_attempts_are_throttled_even_with_the_right_password() -> None:
    client = _client()
    for _ in range(10):
        assert _login(client, password="wrong").status_code == 401
    response = _login(client)
    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) > 0


def test_browser_can_read_the_401_and_preflight_is_allowed() -> None:
    client = _client()
    denied = client.get("/api/v1/notes", headers={"Origin": ORIGIN})
    assert denied.status_code == 401
    assert denied.headers["access-control-allow-origin"] == ORIGIN
    preflight = client.options(
        "/api/v1/notes",
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert preflight.status_code == 200


def test_oversized_anonymous_body_is_rejected_without_reading_it_all() -> None:
    chunks_sent = 0

    def body():
        nonlocal chunks_sent
        for _ in range(1000):
            chunks_sent += 1
            yield b"x" * 1024

    app = create_app(settings=_settings())
    response = TestClient(app).post("/api/v1/auth/login", content=body())
    assert response.status_code == 413

    received = 0

    async def receive() -> dict[str, object]:
        nonlocal received
        received += 1
        return {"type": "http.request", "body": b"x" * 1024, "more_body": True}

    sent: list[dict[str, object]] = []

    async def send(message: dict[str, object]) -> None:
        sent.append(message)

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/auth/login",
        "raw_path": b"/api/v1/auth/login",
        "query_string": b"",
        "headers": [],
    }
    asyncio.run(app(scope, receive, send))
    assert sent[0]["status"] == 413
    assert received < 20


@pytest.mark.parametrize(
    "body",
    [
        b'{"username": "\\ud800", "password": "secret-value"}',
        b'{"username": NaN, "password": "secret-value"}',
        b'{"password": "secret-value"}',
    ],
)
def test_invalid_login_payload_is_a_422_that_does_not_echo_the_input(body: bytes) -> None:
    response = TestClient(create_app(settings=_settings()), raise_server_exceptions=False).post(
        "/api/v1/auth/login", content=body, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"]
    assert "secret-value" not in response.text
