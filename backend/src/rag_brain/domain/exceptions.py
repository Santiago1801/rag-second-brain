"""Domain exception hierarchy.

All domain and adapter errors map to these explicit types so presentation
can translate failures consistently without leaking infrastructure details.
"""

from __future__ import annotations


class DomainError(Exception):
    """Base class for all domain-level errors."""


class ConfigurationError(DomainError):
    """Raised when application or provider configuration violates domain invariants."""


class ProviderConnectionError(DomainError):
    """Raised when an external or local AI provider cannot be reached or fails."""


class EmbeddingDimensionMismatchError(DomainError):
    """Raised when returned embedding vectors do not match the configured dimension."""

    def __init__(self, expected: int, actual: int, model: str) -> None:
        self.expected = expected
        self.actual = actual
        self.model = model
        super().__init__(
            f"Embedding model '{model}' returned {actual} dimensions, expected {expected}."
        )


class NoteNotFoundError(DomainError):
    """Raised when a requested note does not exist."""

    def __init__(self, note_id: str) -> None:
        self.note_id = note_id
        super().__init__(f"Note '{note_id}' was not found.")


class InvalidNoteError(DomainError):
    """Raised when note attributes or storage paths violate domain invariants."""
