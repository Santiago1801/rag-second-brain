"""Authentication use case for the single-user application."""

from __future__ import annotations

from rag_brain.domain.entities.auth import AuthCredentials
from rag_brain.domain.exceptions import InvalidCredentialsError
from rag_brain.domain.ports.auth_ports import SessionTokenPort
from rag_brain.domain.services.login_throttle import LoginThrottle


class LoginUseCase:
    """Exchange valid credentials for a session token."""

    def __init__(
        self,
        credentials: AuthCredentials,
        tokens: SessionTokenPort,
        throttle: LoginThrottle,
    ) -> None:
        self._credentials = credentials
        self._tokens = tokens
        self._throttle = throttle

    def execute(self, username: str, password: str) -> str:
        """Return a session token or raise when the credentials are rejected."""
        self._throttle.register_attempt()
        if not self._credentials.matches(username, password):
            raise InvalidCredentialsError()
        self._throttle.reset()
        return self._tokens.issue()
