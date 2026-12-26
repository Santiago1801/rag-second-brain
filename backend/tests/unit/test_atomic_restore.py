"""Unit tests for the atomic backup restore: safety backup, file staging, and compensation."""

from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Sequence
from pathlib import Path

import pytest

from rag_brain.application.use_cases.backup import ImportBackupUseCase
from rag_brain.application.use_cases.ingestion import ReindexAllResult
from rag_brain.domain.entities.graph import GraphRebuildResult
from rag_brain.domain.exceptions import BackupRestoreFailedError, FileSwapRollbackError
from rag_brain.infrastructure.config.settings import Settings
from rag_brain.infrastructure.storage.local_backup_storage import (
    LocalBackupFileStorage,
    LocalSafetyBackupStorage,
)
from rag_brain.presentation.main import create_app

_PREVIOUS_SNAPSHOT: dict[str, object] = {"documents": [{"id": "old-doc"}]}
_INCOMING_SNAPSHOT: dict[str, list[object]] = {
    "documents": [],
    "chat_conversations": [],
    "chat_messages": [],
    "study_decks": [],
    "flashcards": [],
    "flashcard_review_logs": [],
    "quiz_sessions": [],
    "quiz_attempts": [],
}


class ScriptedDataPort:
    def __init__(self, log: list[str], *, fail_on_restore_call: int | None = None) -> None:
        self._log = log
        self._fail_on_restore_call = fail_on_restore_call
        self.restored: list[dict[str, object]] = []

    def export_logical_snapshot(self) -> dict[str, object]:
        self._log.append("db.export")
        return dict(_PREVIOUS_SNAPSHOT)

    def restore_logical_snapshot(self, snapshot: dict[str, object]) -> dict[str, int]:
        self._log.append("db.restore")
        if self._fail_on_restore_call == len(self.restored) + 1:
            self.restored.append(snapshot)
            raise RuntimeError("database is down")
        self.restored.append(snapshot)
        return {"documents": 0}


class ScriptedFilePort:
    def __init__(
        self,
        log: list[str],
        *,
        fail_stage: bool = False,
        fail_commit: bool = False,
    ) -> None:
        self._log = log
        self._fail_stage = fail_stage
        self._fail_commit = fail_commit

    def list_user_files(self) -> list[tuple[str, bytes]]:
        self._log.append("files.list")
        return [("notes/old.md", b"# old")]

    def stage_user_files(self, files: Sequence[tuple[str, bytes]]) -> int:
        self._log.append("files.stage")
        if self._fail_stage:
            raise OSError("disk full")
        return len(files)

    def commit_staged_files(self) -> None:
        self._log.append("files.commit")
        if self._fail_commit:
            raise OSError("folder locked by another program")

    def discard_staged_files(self) -> None:
        self._log.append("files.discard")


class ScriptedSafetyStorage:
    def __init__(self, log: list[str], *, fail: bool = False) -> None:
        self._log = log
        self._fail = fail
        self.saved: list[tuple[str, bytes]] = []

    def save_safety_backup(self, filename: str, zip_bytes: bytes) -> str:
        self._log.append("safety.save")
        if self._fail:
            raise OSError("cannot write backups/")
        self.saved.append((filename, zip_bytes))
        return f"backups/{filename}"


class UnusedReindexRunner:
    def execute(self, force: bool = True) -> ReindexAllResult:
        raise AssertionError("Reindex must not run in these scenarios.")


class UnusedGraphRebuilder:
    def execute(self) -> GraphRebuildResult:
        raise AssertionError("Graph rebuild must not run in these scenarios.")


def _incoming_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w") as archive:
        archive.writestr("manifest.json", json.dumps({"format_version": "1.0"}))
        archive.writestr("database.json", json.dumps(_INCOMING_SNAPSHOT))
        archive.writestr("files/notes/new.md", b"# new")
    return buffer.getvalue()


def _use_case(
    data_port: ScriptedDataPort,
    file_port: ScriptedFilePort,
    safety: ScriptedSafetyStorage,
) -> ImportBackupUseCase:
    return ImportBackupUseCase(
        data_port,
        file_port,
        UnusedReindexRunner(),
        UnusedGraphRebuilder(),
        safety_backup_port=safety,
    )


def test_restore_saves_safety_backup_of_current_state_before_touching_anything() -> None:
    log: list[str] = []
    safety = ScriptedSafetyStorage(log)

    result = _use_case(ScriptedDataPort(log), ScriptedFilePort(log), safety).execute(
        _incoming_zip(), reindex=False
    )

    assert log == [
        "db.export",
        "files.list",
        "safety.save",
        "files.stage",
        "db.restore",
        "files.commit",
    ]
    filename, zip_bytes = safety.saved[0]
    assert filename.startswith("pre-restore-") and filename.endswith(".zip")
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        assert json.loads(archive.read("database.json")) == _PREVIOUS_SNAPSHOT
        assert archive.read("files/notes/old.md") == b"# old"
    assert result.safety_backup_path == f"backups/{filename}"
    assert result.files_restored == 1


def test_restore_aborts_without_changes_when_safety_backup_cannot_be_saved() -> None:
    log: list[str] = []

    with pytest.raises(OSError):
        _use_case(
            ScriptedDataPort(log), ScriptedFilePort(log), ScriptedSafetyStorage(log, fail=True)
        ).execute(_incoming_zip(), reindex=False)

    assert "files.stage" not in log
    assert "db.restore" not in log


def test_restore_discards_staging_and_skips_database_when_staging_fails() -> None:
    log: list[str] = []

    with pytest.raises(OSError):
        _use_case(
            ScriptedDataPort(log),
            ScriptedFilePort(log, fail_stage=True),
            ScriptedSafetyStorage(log),
        ).execute(_incoming_zip(), reindex=False)

    assert "db.restore" not in log
    assert log[-1] == "files.discard"


def test_restore_discards_staged_files_when_database_restore_fails() -> None:
    log: list[str] = []

    with pytest.raises(RuntimeError):
        _use_case(
            ScriptedDataPort(log, fail_on_restore_call=1),
            ScriptedFilePort(log),
            ScriptedSafetyStorage(log),
        ).execute(_incoming_zip(), reindex=False)

    assert "files.commit" not in log
    assert log[-1] == "files.discard"


def test_restore_puts_previous_database_back_when_file_swap_fails() -> None:
    log: list[str] = []
    data_port = ScriptedDataPort(log)

    with pytest.raises(BackupRestoreFailedError) as excinfo:
        _use_case(
            data_port,
            ScriptedFilePort(log, fail_commit=True),
            ScriptedSafetyStorage(log),
        ).execute(_incoming_zip(), reindex=False)

    assert data_port.restored[-1] == _PREVIOUS_SNAPSHOT
    assert log[-2:] == ["db.restore", "files.discard"]
    assert "backups/pre-restore-" in str(excinfo.value)


def test_restore_points_to_safety_backup_when_compensation_also_fails() -> None:
    log: list[str] = []

    with pytest.raises(BackupRestoreFailedError) as excinfo:
        _use_case(
            ScriptedDataPort(log, fail_on_restore_call=2),
            ScriptedFilePort(log, fail_commit=True),
            ScriptedSafetyStorage(log),
        ).execute(_incoming_zip(), reindex=False)

    assert log[-1] == "files.discard"
    message = str(excinfo.value)
    assert "backups/pre-restore-" in message
    assert "manually" in message


def _write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def test_stage_and_commit_swap_user_files_and_keep_gitkeep(tmp_path: Path) -> None:
    _write(tmp_path / "notes" / ".gitkeep", b"")
    _write(tmp_path / "notes" / "old.md", b"# old")
    _write(tmp_path / "imports" / "old.pdf", b"%PDF")
    storage = LocalBackupFileStorage(data_dir=tmp_path)

    assert storage.stage_user_files([("notes/sub/new.md", b"# new")]) == 1
    assert (tmp_path / "notes" / "old.md").exists()  # live files untouched until commit

    storage.commit_staged_files()

    assert (tmp_path / "notes" / "sub" / "new.md").read_bytes() == b"# new"
    assert (tmp_path / "notes" / ".gitkeep").exists()
    assert not (tmp_path / "notes" / "old.md").exists()
    assert not (tmp_path / "imports" / "old.pdf").exists()
    assert (tmp_path / "imports").is_dir()
    assert not (tmp_path / ".restore-staging").exists()
    assert not (tmp_path / ".restore-previous").exists()


def test_discard_staged_files_leaves_live_files_untouched(tmp_path: Path) -> None:
    _write(tmp_path / "notes" / "old.md", b"# old")
    storage = LocalBackupFileStorage(data_dir=tmp_path)

    storage.stage_user_files([("notes/new.md", b"# new")])
    storage.discard_staged_files()

    assert (tmp_path / "notes" / "old.md").read_bytes() == b"# old"
    assert not (tmp_path / "notes" / "new.md").exists()
    assert not (tmp_path / ".restore-staging").exists()


def test_stage_rejects_unsafe_paths_before_writing_anything(tmp_path: Path) -> None:
    storage = LocalBackupFileStorage(data_dir=tmp_path)

    with pytest.raises(Exception, match="traversal"):
        storage.stage_user_files([("notes/ok.md", b"ok"), ("notes/../../escape.txt", b"bad")])

    assert not (tmp_path / ".restore-staging").exists()


def test_commit_rolls_back_folder_swap_when_a_rename_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(tmp_path / "notes" / "old.md", b"# old")
    _write(tmp_path / "imports" / "old.pdf", b"%PDF")
    storage = LocalBackupFileStorage(data_dir=tmp_path)
    storage.stage_user_files([("notes/new.md", b"# new"), ("imports/new.pdf", b"%NEW")])

    original_rename = Path.rename
    staged_imports = (tmp_path / ".restore-staging" / "imports").resolve()

    def flaky_rename(self: Path, target: str | Path) -> Path:
        if self.resolve() == staged_imports:
            raise OSError("imports folder is locked")
        return original_rename(self, target)

    monkeypatch.setattr(Path, "rename", flaky_rename)

    with pytest.raises(OSError):
        storage.commit_staged_files()

    assert (tmp_path / "notes" / "old.md").read_bytes() == b"# old"
    assert not (tmp_path / "notes" / "new.md").exists()
    assert (tmp_path / "imports" / "old.pdf").read_bytes() == b"%PDF"


def test_safety_backup_storage_writes_under_backups_and_keeps_latest(tmp_path: Path) -> None:
    storage = LocalSafetyBackupStorage(data_dir=tmp_path, keep_latest=2)

    for index in range(3):
        relative = storage.save_safety_backup(f"pre-restore-2026010{index}.zip", b"zip")
        assert relative == f"backups/pre-restore-2026010{index}.zip"

    remaining = sorted(path.name for path in (tmp_path / "backups").iterdir())
    assert remaining == ["pre-restore-20260101.zip", "pre-restore-20260102.zip"]


def test_safety_backup_storage_rejects_path_like_filenames(tmp_path: Path) -> None:
    storage = LocalSafetyBackupStorage(data_dir=tmp_path)

    with pytest.raises(ValueError):
        storage.save_safety_backup("../escape.zip", b"zip")


def test_backup_restore_failed_error_maps_to_http_500(tmp_path: Path) -> None:
    app = create_app(settings=Settings(data_dir=str(tmp_path)))
    handler = app.exception_handlers[BackupRestoreFailedError]
    coro = handler(None, BackupRestoreFailedError("restore failed"))  # type: ignore[arg-type]
    try:
        coro.send(None)
    except StopIteration as stop:
        response = stop.value
    else:
        pytest.fail("Expected exception handler coroutine to complete immediately.")

    assert response.status_code == 500
    assert b"restore failed" in response.body


def test_restore_says_restore_manually_when_folder_rollback_also_fails() -> None:
    log: list[str] = []

    class RollbackFailingFilePort(ScriptedFilePort):
        def commit_staged_files(self) -> None:
            self._log.append("files.commit")
            raise FileSwapRollbackError("old files left in data/.restore-previous/")

    data_port = ScriptedDataPort(log)
    with pytest.raises(BackupRestoreFailedError) as excinfo:
        _use_case(data_port, RollbackFailingFilePort(log), ScriptedSafetyStorage(log)).execute(
            _incoming_zip(), reindex=False
        )

    message = str(excinfo.value)
    assert data_port.restored[-1] == _PREVIOUS_SNAPSHOT
    assert "manually" in message
    assert ".restore-previous" in message
    assert "were put back" not in message


def test_restore_compensates_database_for_any_error_raised_by_file_swap() -> None:
    log: list[str] = []

    class BuggyFilePort(ScriptedFilePort):
        def commit_staged_files(self) -> None:
            raise RuntimeError("unexpected bug")

    data_port = ScriptedDataPort(log)
    with pytest.raises(BackupRestoreFailedError):
        _use_case(data_port, BuggyFilePort(log), ScriptedSafetyStorage(log)).execute(
            _incoming_zip(), reindex=False
        )

    assert data_port.restored[-1] == _PREVIOUS_SNAPSHOT


def test_undo_failure_raises_file_swap_rollback_error_and_keeps_previous_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(tmp_path / "notes" / "old.md", b"# old")
    storage = LocalBackupFileStorage(data_dir=tmp_path)
    storage.stage_user_files([("notes/new.md", b"# new")])

    original_rename = Path.rename
    previous_notes = (tmp_path / ".restore-previous" / "notes").resolve()
    staged_imports = (tmp_path / ".restore-staging" / "imports").resolve()

    def flaky_rename(self: Path, target: str | Path) -> Path:
        if self.resolve() in (staged_imports, previous_notes):
            raise OSError("locked")
        return original_rename(self, target)

    monkeypatch.setattr(Path, "rename", flaky_rename)

    with pytest.raises(FileSwapRollbackError):
        storage.commit_staged_files()

    assert (tmp_path / ".restore-previous" / "notes" / "old.md").read_bytes() == b"# old"


def test_stage_refuses_when_an_interrupted_restore_left_previous_files(tmp_path: Path) -> None:
    _write(tmp_path / ".restore-previous" / "notes" / "precious.md", b"# only copy")
    storage = LocalBackupFileStorage(data_dir=tmp_path)

    with pytest.raises(BackupRestoreFailedError, match=".restore-previous"):
        storage.stage_user_files([("notes/new.md", b"# new")])

    assert (tmp_path / ".restore-previous" / "notes" / "precious.md").exists()


def test_discard_raises_when_stale_staging_cannot_be_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write(tmp_path / ".restore-staging" / "notes" / "stale.md", b"stale")
    storage = LocalBackupFileStorage(data_dir=tmp_path)
    monkeypatch.setattr(
        "rag_brain.infrastructure.storage.local_backup_storage.shutil.rmtree",
        lambda *_args, **_kwargs: None,
    )

    with pytest.raises(OSError, match="staging"):
        storage.stage_user_files([("notes/new.md", b"# new")])


def test_safety_backup_pruning_never_deletes_the_file_just_written(tmp_path: Path) -> None:
    storage = LocalSafetyBackupStorage(data_dir=tmp_path, keep_latest=2)
    for name in ("pre-restore-manual-a.zip", "pre-restore-manual-b.zip"):
        _write(tmp_path / "backups" / name, b"old")

    relative = storage.save_safety_backup("pre-restore-20260101-000000-000001.zip", b"new")

    assert (tmp_path / relative).read_bytes() == b"new"
    assert len(list((tmp_path / "backups").iterdir())) == 2


def test_two_restores_in_the_same_second_keep_distinct_safety_backups() -> None:
    log: list[str] = []
    safety = ScriptedSafetyStorage(log)
    for _ in range(2):
        _use_case(ScriptedDataPort(log), ScriptedFilePort(log), safety).execute(
            _incoming_zip(), reindex=False
        )

    first, second = (name for name, _ in safety.saved)
    assert first != second
