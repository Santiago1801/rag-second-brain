"""ASGI middleware that requires a session on every route by default."""

from __future__ import annotations

from collections.abc import Collection

from fastapi.responses import JSONResponse
from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from rag_brain.domain.ports.auth_ports import SessionTokenPort

SESSION_COOKIE = "rag_brain_session"
PUBLIC_PATHS = frozenset({"/api/v1/auth/status", "/api/v1/auth/login", "/api/v1/auth/logout"})
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
MAX_PUBLIC_BODY_BYTES = 16 * 1024


def has_valid_session(connection: HTTPConnection, tokens: SessionTokenPort) -> bool:
    """Validate the session cookie."""
    return tokens.is_valid(connection.cookies.get(SESSION_COOKIE, ""))


def is_cross_origin_write(connection: HTTPConnection, trusted_origins: Collection[str]) -> bool:
    """Detect CSRF: browsers attach the cookie on their own, but cannot forge `Origin`.

    `SameSite=Strict` already blocks other sites; this also covers same-site origins, such
    as another subdomain or another localhost port. Non-browser clients send no `Origin`.
    """
    origin = connection.headers.get("Origin")
    if connection.scope["method"] in SAFE_METHODS or origin is None:
        return False
    host = connection.headers.get("Host", "")
    return origin not in {f"http://{host}", f"https://{host}", *trusted_origins}


class AuthenticationMiddleware:
    """Rejects requests before their body is read, so anonymous uploads cost nothing."""

    def __init__(
        self,
        app: ASGIApp,
        tokens: SessionTokenPort,
        trusted_origins: Collection[str],
    ) -> None:
        self._app = app
        self._tokens = tokens
        self._trusted_origins = trusted_origins

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        connection = HTTPConnection(scope)
        if is_cross_origin_write(connection, self._trusted_origins):
            forbidden = JSONResponse(
                status_code=403,
                content={"detail": "Cross-origin request rejected. Check CORS_ORIGINS."},
            )
            await forbidden(scope, receive, send)
            return
        if has_valid_session(connection, self._tokens):
            await self._app(scope, receive, send)
            return
        if scope["path"] in PUBLIC_PATHS:
            await self._handle_public(scope, receive, send)
            return
        response = JSONResponse(
            status_code=401,
            content={"detail": "Authentication required."},
        )
        await response(scope, receive, send)

    async def _handle_public(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Buffer the anonymous body up to a small limit, then replay it to the app."""
        messages: list[Message] = []
        size = 0
        more_body = True
        while more_body:
            message = await receive()
            messages.append(message)
            size += len(message.get("body", b""))
            more_body = message.get("more_body", False)
            if size > MAX_PUBLIC_BODY_BYTES:
                response = JSONResponse(
                    status_code=413,
                    content={"detail": "Request body is too large."},
                    headers={"Connection": "close"},
                )
                await response(scope, receive, send)
                return
        pending = iter(messages)

        async def replay() -> Message:
            message = next(pending, None)
            return message if message is not None else await receive()

        await self._app(scope, replay, send)
