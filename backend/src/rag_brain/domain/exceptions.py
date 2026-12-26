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
        supported_label = ", ".join(sorted(supported)) if supported else ".md, .txt, .pdf, .docx"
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


class DeckNotFoundError(DomainError):
    """Raised when a requested study deck does not exist."""

    def __init__(self, deck_id: str) -> None:
        self.deck_id = deck_id
        super().__init__(f"Study deck '{deck_id}' was not found.")


class FlashcardNotFoundError(DomainError):
    """Raised when a requested flashcard does not exist."""

    def __init__(self, flashcard_id: str) -> None:
        self.flashcard_id = flashcard_id
        super().__init__(f"Flashcard '{flashcard_id}' was not found.")


class QuizNotFoundError(DomainError):
    """Raised when a requested quiz session does not exist."""

    def __init__(self, quiz_id: str) -> None:
        self.quiz_id = quiz_id
        super().__init__(f"Quiz session '{quiz_id}' was not found.")


class StructuredGenerationError(DomainError):
    """Raised when an AI model fails to produce valid structured JSON after retries."""


class InsufficientStudyMaterialError(DomainError):
    """Raised when the selected study scope has no usable notes or content."""


class InvalidBackupArchiveError(DomainError):
    """Raised when a backup ZIP archive is malformed, incomplete, or unsafe."""


class BackupRestoreFailedError(DomainError):
    """Raised when a restore could not be completed; the message says where the safety backup is."""


class FileSwapRollbackError(DomainError):
    """Raised when undoing a failed folder swap also fails; previous files are left in place."""


class PayloadTooLargeError(DomainError):
    """Raised when an upload or its decompressed contents exceed the configured size limits."""


class GroupNotFoundError(DomainError):
    """Raised when a requested category/group does not exist."""

    def __init__(self, group_id: str) -> None:
        self.group_id = group_id
        super().__init__(f"Group '{group_id}' was not found.")


class GroupAlreadyExistsError(DomainError):
    """Raised when creating or renaming a group conflicts with an existing group name."""

    def __init__(self, group_name: str) -> None:
        self.group_name = group_name
        super().__init__(f"Group '{group_name}' already exists.")


class InvalidGroupError(DomainError):
    """Raised when group attributes or group references violate domain invariants."""


class ProtectedGroupError(DomainError):
    """Raised when attempting to rename or delete a protected system group (e.g. 'General')."""


class InvalidCredentialsError(DomainError):
    """Raised when the login username or password is wrong."""

    def __init__(self) -> None:
        super().__init__("Invalid username or password.")


class TooManyLoginAttemptsError(DomainError):
    """Raised when the login attempt limit is reached."""

    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = retry_after_seconds
        super().__init__(f"Too many login attempts. Try again in {retry_after_seconds} seconds.")
