"""Authentication HTTP endpoints, public by design."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from rag_brain.infrastructure.security.hmac_session_tokens import SESSION_TTL_SECONDS
from rag_brain.presentation.auth_middleware import SESSION_COOKIE, has_valid_session
from rag_brain.presentation.dependencies import AuthServices, get_auth_services
from rag_brain.presentation.schemas.auth import AuthStatusResponse, LoginRequest

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.get("/status", response_model=AuthStatusResponse)
def get_auth_status(
    request: Request,
    auth: Annotated[AuthServices | None, Depends(get_auth_services)],
) -> AuthStatusResponse:
    """Tell the UI whether it must show the login screen."""
    return AuthStatusResponse(
        auth_required=auth is not None,
        authenticated=auth is None or has_valid_session(request, auth.tokens),
    )


def _is_https(request: Request) -> bool:
    """Detect HTTPS, also when a reverse proxy terminates it.

    A client that forges the header only affects the cookie it receives itself.
    """
    # With chained proxies the first value is the one the browser used.
    forwarded = request.headers.get("X-Forwarded-Proto", "").split(",")[0].strip()
    return request.url.scheme == "https" or forwarded.lower() == "https"


@router.post("/login", status_code=204)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    auth: Annotated[AuthServices | None, Depends(get_auth_services)],
) -> None:
    """Exchange the configured credentials for a session cookie."""
    if auth is None:
        raise HTTPException(status_code=409, detail="Authentication is disabled.")
    response.set_cookie(
        SESSION_COOKIE,
        auth.login.execute(payload.username, payload.password),
        max_age=SESSION_TTL_SECONDS,
        path="/",
        secure=_is_https(request),
        httponly=True,
        samesite="strict",
    )


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response) -> None:
    """Remove the session cookie, which scripts cannot delete themselves."""
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        secure=_is_https(request),
        httponly=True,
        samesite="strict",
    )
