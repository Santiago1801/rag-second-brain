"""Limits login attempts to slow down password guessing."""

from __future__ import annotations

import math
import time
from collections import deque
from collections.abc import Callable
from threading import Lock

from rag_brain.domain.exceptions import TooManyLoginAttemptsError


class LoginThrottle:
    """Sliding-window limit shared by all clients.

    It is not per IP on purpose: behind a reverse proxy every request has the proxy's
    address, and the forwarded headers can be forged.
    """

    def __init__(
        self,
        max_attempts: int = 10,
        window_seconds: float = 60,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_attempts = max_attempts
        self._window_seconds = window_seconds
        self._clock = clock
        self._attempts: deque[float] = deque()
        self._lock = Lock()

    def register_attempt(self) -> None:
        """Count an attempt, or raise when the limit was already reached."""
        with self._lock:
            now = self._clock()
            while self._attempts and now - self._attempts[0] >= self._window_seconds:
                self._attempts.popleft()
            if len(self._attempts) >= self._max_attempts:
                remaining = self._window_seconds - (now - self._attempts[0])
                raise TooManyLoginAttemptsError(retry_after_seconds=math.ceil(remaining))
            self._attempts.append(now)

    def reset(self) -> None:
        """Forget previous attempts after a successful login."""
        with self._lock:
            self._attempts.clear()
