"""Credentials of the single owner of the application."""

from __future__ import annotations

import hmac
from dataclasses import dataclass, field

from rag_brain.domain.exceptions import ConfigurationError


@dataclass(frozen=True)
class AuthCredentials:
    """Username and password required to use the application."""

    username: str
    password: str = field(repr=False)

    def __post_init__(self) -> None:
        if not self.username.strip() or not self.password.strip():
            raise ConfigurationError(
                "AUTH_ENABLED is true, so AUTH_USERNAME and AUTH_PASSWORD must not be empty."
            )

    def matches(self, username: str, password: str) -> bool:
        """Compare in constant time, always checking both values."""
        same_username = hmac.compare_digest(username.encode(), self.username.encode())
        same_password = hmac.compare_digest(password.encode(), self.password.encode())
        return same_username and same_password
