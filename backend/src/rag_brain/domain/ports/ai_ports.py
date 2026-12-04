"""Segregated AI ports enforcing Chat vs Embedding decoupling (ISP)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """Single message in a chat completion request."""

    role: str
    content: str


class ChatModelPort(Protocol):
    """Port for conversational text generation and provider connectivity checks."""

    def generate_reply(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.2,
    ) -> str:
        """Generate a completion reply for the given ordered messages."""
        ...

    def check_connection(self) -> tuple[str, ...]:
        """Verify provider reachability and return discovered model IDs."""
        ...


class EmbeddingPort(Protocol):
    """Port for generating fixed-dimension vector embeddings."""

    @property
    def model_name(self) -> str:
        """Identifier of the configured embedding model."""
        ...

    @property
    def dimensions(self) -> int:
        """Expected dimensionality of every returned embedding vector."""
        ...

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Generate one embedding vector per input text."""
        ...
