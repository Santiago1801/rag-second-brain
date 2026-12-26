"""Stateless session tokens signed with HMAC-SHA256."""

from __future__ import annotations

import hashlib
import hmac
import time
from collections.abc import Callable

from rag_brain.domain.entities.auth import AuthCredentials

SESSION_TTL_SECONDS = 7 * 24 * 60 * 60


class HmacSessionTokens:
    """Implements SessionTokenPort with tokens shaped as `<expiry>.<signature>`.

    The signing key is derived from the credentials, so sessions survive a restart and
    changing the username or password invalidates all of them. The derivation is slow
    (scrypt) to make guessing the password from a leaked token expensive.
    """

    def __init__(
        self,
        credentials: AuthCredentials,
        ttl_seconds: int = SESSION_TTL_SECONDS,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._key = hashlib.scrypt(
            credentials.password.encode(),
            salt=b"rag-brain-session:" + credentials.username.encode(),
            n=2**14,
            r=8,
            p=1,
            dklen=32,
        )
        self._ttl_seconds = ttl_seconds
        self._clock = clock

    def issue(self) -> str:
        """Create a token that expires after the configured lifetime."""
        expiry = str(int(self._clock()) + self._ttl_seconds)
        return f"{expiry}.{self._sign(expiry)}"

    def is_valid(self, token: str) -> bool:
        """Check the signature first; only then trust the expiry."""
        expiry, _, signature = token.partition(".")
        if not hmac.compare_digest(signature.encode(), self._sign(expiry).encode()):
            return False
        return self._clock() < int(expiry)

    def _sign(self, expiry: str) -> str:
        return hmac.new(self._key, expiry.encode(), hashlib.sha256).hexdigest()
