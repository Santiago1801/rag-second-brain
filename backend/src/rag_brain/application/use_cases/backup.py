"""Application use cases for manual ZIP backup export and restore."""

from __future__ import annotations

import io
import json
import re
import zipfile
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import NoReturn, Protocol

from rag_brain.application.use_cases.ingestion import ReindexAllResult
from rag_brain.domain.entities.backup import (
    BACKUP_FORMAT_VERSION,
    BackupExportBundle,
    BackupImportResult,
    BackupManifest,
)
from rag_brain.domain.entities.graph import GraphRebuildResult
from rag_brain.domain.exceptions import (
    BackupRestoreFailedError,
    DomainError,
    FileSwapRollbackError,
    InvalidBackupArchiveError,
    PayloadTooLargeError,
    ProviderConnectionError,
)
from rag_brain.domain.ports.backup_ports import (
    BackupDataPort,
    BackupFileArchivePort,
    SafetyBackupStoragePort,
)

APP_VERSION = "0.1.0"
SAFETY_BACKUP_FILENAME_PREFIX = "pre-restore-"
MANIFEST_ENTRY = "manifest.json"
DATABASE_ENTRY = "database.json"
ALLOWED_USER_PREFIXES = ("notes", "imports")
EXPECTED_TABLES = (
    "groups",
    "documents",
    "chat_conversations",
    "chat_messages",
    "study_decks",
    "flashcards",
    "flashcard_review_logs",
    "quiz_sessions",
    "quiz_attempts",
)
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")


@dataclass(frozen=True, slots=True)
class ArchiveLimits:
    """Upper bounds checked against ZIP headers before anything is decompressed."""

    max_entries: int = 20_000
    max_entry_bytes: int = 256 * 1024 * 1024
    max_total_bytes: int = 1024 * 1024 * 1024


def _enforce_archive_limits(infos: list[zipfile.ZipInfo], limits: ArchiveLimits) -> None:
    """Reject zip bombs using declared sizes; `zipfile` never reads past a member's file_size."""
    if len(infos) > limits.max_entries:
        raise PayloadTooLargeError(
            f"Backup archive has {len(infos)} entries; the limit is {limits.max_entries}."
        )
    total = 0
    for info in infos:
        if info.file_size > limits.max_entry_bytes:
            raise PayloadTooLargeError(
                f"Backup entry '{info.filename}' expands to {info.file_size} bytes; "
                f"the per-file limit is {limits.max_entry_bytes} bytes."
            )
        total += info.file_size
    if total > limits.max_total_bytes:
        raise PayloadTooLargeError(
            f"Backup archive expands to {total} bytes; the limit is {limits.max_total_bytes} bytes."
        )


class ReindexRunner(Protocol):
    """Minimal protocol satisfied by ReindexAllDocumentsUseCase."""

    def execute(self, *, force: bool = True) -> ReindexAllResult:
        ...


class GraphRebuildRunner(Protocol):
    """Minimal protocol satisfied by RebuildSemanticGraphCacheUseCase."""

    def execute(self) -> GraphRebuildResult:
        ...


def _validate_user_relative_path(relative_path: str) -> str:
    """Validate a relative file path under `notes/` or `imports/` (no traversal or secrets)."""
    if not relative_path or "\x00" in relative_path or "\\" in relative_path:
        raise InvalidBackupArchiveError(f"Unsafe file path in backup: '{relative_path}'.")
    if _WINDOWS_DRIVE_RE.match(relative_path) or ":" in relative_path:
        raise InvalidBackupArchiveError(f"Windows drive path is not allowed: '{relative_path}'.")
    if relative_path.startswith("/") or relative_path.startswith("~"):
        raise InvalidBackupArchiveError(f"Absolute path is not allowed: '{relative_path}'.")

    posix = PurePosixPath(relative_path)
    if posix.is_absolute() or ".." in posix.parts or "." in posix.parts:
        raise InvalidBackupArchiveError(f"Path traversal is not allowed: '{relative_path}'.")
    if len(posix.parts) < 2 or posix.parts[0] not in ALLOWED_USER_PREFIXES:
        raise InvalidBackupArchiveError(
            f"Backup user file must reside under 'notes/' or 'imports/': '{relative_path}'."
        )
    if posix.name in {"", ".gitkeep", ".env", "settings.json"}:
        raise InvalidBackupArchiveError(f"Disallowed filename in backup: '{relative_path}'.")

    return posix.as_posix()


def _validate_archive_member_path(member_name: str, *, is_dir: bool) -> str | None:
    """Validate every ZIP member against zip-slip and return relative user path if applicable."""
    if not member_name or "\x00" in member_name or "\\" in member_name:
        raise InvalidBackupArchiveError(f"Unsafe ZIP member path: '{member_name}'.")
    if _WINDOWS_DRIVE_RE.match(member_name) or ":" in member_name:
        raise InvalidBackupArchiveError(
            f"Windows drive path is not allowed in backup archive: '{member_name}'."
        )
    if member_name.startswith("/") or member_name.startswith("~"):
        raise InvalidBackupArchiveError(
            f"Absolute path is not allowed in backup archive: '{member_name}'."
        )

    cleaned = member_name.rstrip("/") if is_dir else member_name
    posix = PurePosixPath(cleaned)
    if posix.is_absolute() or ".." in posix.parts or "." in posix.parts:
        raise InvalidBackupArchiveError(
            f"Zip-slip path traversal detected in backup archive: '{member_name}'."
        )

    if is_dir:
        if posix.parts not in (
            ("files",),
            ("files", "notes"),
            ("files", "imports"),
        ) and not (
            len(posix.parts) >= 2
            and posix.parts[0] == "files"
            and posix.parts[1] in ALLOWED_USER_PREFIXES
        ):
            raise InvalidBackupArchiveError(
                f"Unexpected directory entry in backup archive: '{member_name}'."
            )
        return None

    if member_name in {MANIFEST_ENTRY, DATABASE_ENTRY}:
        return None

    if len(posix.parts) < 3 or posix.parts[0] != "files":
        raise InvalidBackupArchiveError(
            f"Unexpected entry outside 'files/notes/' or 'files/imports/': '{member_name}'."
        )

    user_relative = PurePosixPath(*posix.parts[1:]).as_posix()
    return _validate_user_relative_path(user_relative)


def _count_table_rows(snapshot: dict[str, object], table_name: str) -> int:
    rows = snapshot.get(table_name)
    return len(rows) if isinstance(rows, list) else 0


def _validate_database_snapshot(payload: object) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise InvalidBackupArchiveError("`database.json` must contain a JSON object.")
    for table_name in EXPECTED_TABLES:
        rows = payload.get(table_name, [])
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise InvalidBackupArchiveError(
                f"`database.json` table '{table_name}' must be a list of JSON objects."
            )
    return payload


class ExportBackupUseCase:
    """Create a portable local `.zip` backup containing logical tables and user files."""

    def __init__(
        self,
        backup_data_port: BackupDataPort,
        backup_files_port: BackupFileArchivePort,
    ) -> None:
        self._backup_data_port = backup_data_port
        self._backup_files_port = backup_files_port

    def execute(self) -> BackupExportBundle:
        return _build_backup_bundle(
            self._backup_data_port.export_logical_snapshot(),
            self._backup_files_port.list_user_files(),
            filename_prefix="second-brain-backup-",
        )


def _build_backup_bundle(
    snapshot: dict[str, object],
    raw_files: list[tuple[str, bytes]],
    *,
    filename_prefix: str,
    timestamp_format: str = "%Y%m%d-%H%M%S",
) -> BackupExportBundle:
    """Pack a logical snapshot and user files into a portable `.zip` backup."""
    safe_files: list[tuple[str, bytes]] = []
    for relative_path, content in sorted(raw_files, key=lambda item: item[0]):
        normalized = _validate_user_relative_path(relative_path)
        safe_files.append((normalized, content))

    created_at = datetime.now(UTC)
    manifest = BackupManifest(
        format_version=BACKUP_FORMAT_VERSION,
        created_at=created_at,
        app_version=APP_VERSION,
        document_count=_count_table_rows(snapshot, "documents"),
        conversation_count=_count_table_rows(snapshot, "chat_conversations"),
        deck_count=_count_table_rows(snapshot, "study_decks"),
        flashcard_count=_count_table_rows(snapshot, "flashcards"),
        quiz_count=_count_table_rows(snapshot, "quiz_sessions"),
        file_count=len(safe_files),
        includes_embeddings=False,
    )

    manifest_dict = asdict(manifest)
    manifest_dict["created_at"] = manifest.created_at.isoformat()

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            MANIFEST_ENTRY,
            json.dumps(manifest_dict, ensure_ascii=False, indent=2),
        )
        archive.writestr(
            DATABASE_ENTRY,
            json.dumps(snapshot, ensure_ascii=False, indent=2),
        )
        for relative_path, file_bytes in safe_files:
            archive.writestr(f"files/{relative_path}", file_bytes)

    filename = f"{filename_prefix}{created_at.strftime(timestamp_format)}.zip"
    return BackupExportBundle(
        filename=filename,
        zip_bytes=buffer.getvalue(),
        manifest=manifest,
    )


class ImportBackupUseCase:
    """Validate and restore a `.zip` backup archive, optionally reindexing vectors & graph."""

    def __init__(
        self,
        backup_data_port: BackupDataPort,
        backup_files_port: BackupFileArchivePort,
        reindex_use_case: ReindexRunner,
        rebuild_graph_use_case: GraphRebuildRunner,
        *,
        safety_backup_port: SafetyBackupStoragePort,
        limits: ArchiveLimits | None = None,
    ) -> None:
        self._safety_backup_port = safety_backup_port
        self._backup_data_port = backup_data_port
        self._backup_files_port = backup_files_port
        self._reindex_use_case = reindex_use_case
        self._rebuild_graph_use_case = rebuild_graph_use_case
        self._limits = limits or ArchiveLimits()

    def execute(self, zip_bytes: bytes, *, reindex: bool = True) -> BackupImportResult:
        if not zip_bytes:
            raise InvalidBackupArchiveError("Backup file is empty.")

        try:
            archive = zipfile.ZipFile(io.BytesIO(zip_bytes), mode="r")
        except zipfile.BadZipFile as exc:
            raise InvalidBackupArchiveError("Uploaded file is not a valid ZIP archive.") from exc

        with archive:
            extracted_files: list[tuple[str, bytes]] = []
            seen_file_paths: set[str] = set()
            has_manifest = False
            has_database = False
            members = archive.infolist()
            _enforce_archive_limits(members, self._limits)

            for info in members:
                user_rel_path = _validate_archive_member_path(info.filename, is_dir=info.is_dir())
                if info.is_dir():
                    continue
                if info.filename == MANIFEST_ENTRY:
                    has_manifest = True
                    continue
                if info.filename == DATABASE_ENTRY:
                    has_database = True
                    continue
                if user_rel_path is not None:
                    if user_rel_path in seen_file_paths:
                        raise InvalidBackupArchiveError(
                            f"Duplicate file path in backup archive: '{user_rel_path}'."
                        )
                    seen_file_paths.add(user_rel_path)
                    extracted_files.append((user_rel_path, archive.read(info.filename)))

            if not has_manifest or not has_database:
                raise InvalidBackupArchiveError(
                    "Backup archive is missing required `manifest.json` or `database.json`."
                )

            try:
                manifest_raw = json.loads(archive.read(MANIFEST_ENTRY).decode("utf-8"))
                database_raw = json.loads(archive.read(DATABASE_ENTRY).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise InvalidBackupArchiveError(
                    f"Backup archive contains invalid JSON metadata: {exc}"
                ) from exc

        if not isinstance(manifest_raw, dict) or not manifest_raw.get("format_version"):
            raise InvalidBackupArchiveError(
                "`manifest.json` must be a JSON object containing `format_version`."
            )

        snapshot = _validate_database_snapshot(database_raw)

        # 1. Keep a copy of the current state; abort before any change if it cannot be saved.
        previous_snapshot = self._backup_data_port.export_logical_snapshot()
        safety_bundle = _build_backup_bundle(
            previous_snapshot,
            self._backup_files_port.list_user_files(),
            filename_prefix=SAFETY_BACKUP_FILENAME_PREFIX,
            # Microseconds keep two restores in the same second from sharing one safety backup.
            timestamp_format="%Y%m%d-%H%M%S-%f",
        )
        safety_backup_path = self._save_safety_backup(safety_bundle)

        # 2. Stage files next to the live ones; nothing visible changes yet.
        try:
            files_restored = self._backup_files_port.stage_user_files(extracted_files)
        except BaseException:
            self._backup_files_port.discard_staged_files()
            raise

        # 3. Replace the database in a single transaction (rolled back by the adapter on error).
        try:
            restored_counts = self._backup_data_port.restore_logical_snapshot(snapshot)
        except InvalidBackupArchiveError:
            self._backup_files_port.discard_staged_files()
            raise
        except (KeyError, TypeError, ValueError) as exc:
            self._backup_files_port.discard_staged_files()
            raise InvalidBackupArchiveError(
                f"Backup `database.json` contains malformed records: {exc}"
            ) from exc
        except BaseException:
            self._backup_files_port.discard_staged_files()
            raise

        # 4. Swap the folders; if that fails, put the previous database back.
        try:
            self._backup_files_port.commit_staged_files()
        except Exception as swap_error:
            self._compensate_failed_swap(previous_snapshot, safety_backup_path, swap_error)

        reindexed_documents = 0
        reindex_warning: str | None = None

        if reindex and restored_counts.get("documents", 0) > 0:
            try:
                reindex_result = self._reindex_use_case.execute(force=True)
                reindexed_documents = reindex_result.indexed_documents
                if reindex_result.failed_documents > 0:
                    first_error = next(
                        (item.error for item in reindex_result.results if item.error),
                        "Embedding provider returned an error.",
                    )
                    reindex_warning = (
                        f"Restored all data, but {reindex_result.failed_documents} of "
                        f"{reindex_result.total_documents} document(s) could not be reindexed: "
                        f"{first_error}"
                    )
                elif reindexed_documents > 0:
                    self._rebuild_graph_use_case.execute()
            except (ProviderConnectionError, DomainError, OSError) as exc:
                reindex_warning = (
                    "Restored all notes and learning progress, but automatic reindexing failed: "
                    f"{exc}"
                )

        return BackupImportResult(
            documents_restored=restored_counts.get("documents", 0),
            conversations_restored=restored_counts.get("chat_conversations", 0),
            messages_restored=restored_counts.get("chat_messages", 0),
            decks_restored=restored_counts.get("study_decks", 0),
            flashcards_restored=restored_counts.get("flashcards", 0),
            review_logs_restored=restored_counts.get("flashcard_review_logs", 0),
            quizzes_restored=restored_counts.get("quiz_sessions", 0),
            quiz_attempts_restored=restored_counts.get("quiz_attempts", 0),
            files_restored=files_restored,
            reindexed_documents=reindexed_documents,
            reindex_warning=reindex_warning,
            safety_backup_path=safety_backup_path,
        )

    def _save_safety_backup(self, bundle: BackupExportBundle) -> str:
        return self._safety_backup_port.save_safety_backup(bundle.filename, bundle.zip_bytes)

    def _compensate_failed_swap(
        self,
        previous_snapshot: dict[str, object],
        safety_backup_path: str,
        swap_error: Exception,
    ) -> NoReturn:
        try:
            self._backup_data_port.restore_logical_snapshot(previous_snapshot)
        except Exception as compensation_error:
            raise BackupRestoreFailedError(
                f"Restore failed while replacing files ({swap_error}) and the previous database "
                f"could not be put back ({compensation_error}). Restore it manually from the "
                f"safety backup '{safety_backup_path}'."
            ) from compensation_error
        finally:
            try:
                self._backup_files_port.discard_staged_files()
            except OSError:
                pass  # the staging folder is harmless leftover; the next restore reports it
        if isinstance(swap_error, FileSwapRollbackError):
            raise BackupRestoreFailedError(
                f"Restore failed while replacing files and the folders could not be put back: "
                f"{swap_error} The previous database was restored; restore your files manually "
                f"from there or from the safety backup '{safety_backup_path}'."
            ) from swap_error
        raise BackupRestoreFailedError(
            f"Restore failed while replacing files ({swap_error}). Your previous notes and "
            f"database were put back; reindex your documents. A safety backup is at "
            f"'{safety_backup_path}'."
        ) from swap_error
