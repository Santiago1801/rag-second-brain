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


class UnsupportedFileFormatError(DomainError):
    """Raised when an uploaded file uses an unsupported file extension."""

    def __init__(self, extension: str, supported: tuple[str, ...] = ()) -> None:
        self.extension = extension
        self.supported = supported
        supported_label = ", ".join(sorted(supported)) if supported else ".md, .txt, .pdf"
        display_ext = extension or "<none>"
        super().__init__(
            f"Unsupported file format '{display_ext}'. Supported formats: {supported_label}."
        )


class EmptyDocumentContentError(DomainError):
    """Raised when a document contains no indexable text (e.g., scanned PDF without OCR)."""

    def __init__(self, filename: str | None = None) -> None:
        self.filename = filename
        target = f" '{filename}'" if filename else ""
        super().__init__(
            f"Document{target} does not contain enough extractable text to index. "
            "If this is a scanned PDF without a text layer, OCR is required first."
        )


class EmbeddingModelMismatchError(DomainError):
    """Raised when the configured embedding model differs from existing indexed chunks."""

    def __init__(
        self,
        *,
        indexed_model: str,
        indexed_dimensions: int,
        configured_model: str,
        configured_dimensions: int,
    ) -> None:
        self.indexed_model = indexed_model
        self.indexed_dimensions = indexed_dimensions
        self.configured_model = configured_model
        self.configured_dimensions = configured_dimensions
        super().__init__(
            f"Active index uses embedding model '{indexed_model}' ({indexed_dimensions}d), "
            f"but current configuration uses '{configured_model}' ({configured_dimensions}d). "
            "Run a full reindex to rebuild vectors with the new model."
        )


class ConversationNotFoundError(DomainError):
    """Raised when a requested chat conversation does not exist."""

    def __init__(self, conversation_id: str) -> None:
        self.conversation_id = conversation_id
        super().__init__(f"Conversation '{conversation_id}' was not found.")
