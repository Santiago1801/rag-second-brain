"""Domain port for issuing and validating session tokens."""

from __future__ import annotations

from typing import Protocol


class SessionTokenPort(Protocol):
    """Port for the tokens that prove a successful login."""

    def issue(self) -> str:
        """Create a new session token."""
        ...

    def is_valid(self, token: str) -> bool:
        """Return whether the token is authentic and has not expired."""
        ...
