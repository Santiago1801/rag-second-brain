"""Unit tests for document categories (groups) domain, use cases, API, and backup integration."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from rag_brain.application.use_cases.backup import ExportBackupUseCase, ImportBackupUseCase
from rag_brain.application.use_cases.groups import (
    CreateGroupUseCase,
    DeleteGroupUseCase,
    ListGroupsUseCase,
    UpdateGroupUseCase,
)
from rag_brain.application.use_cases.ingestion import (
    ImportDocumentUseCase,
    IndexDocumentUseCase,
)
from rag_brain.application.use_cases.notes import (
    CreateNoteUseCase,
    ListNotesUseCase,
    UpdateNoteUseCase,
)
from rag_brain.domain.entities.group import (
    DEFAULT_GROUP_NAME,
    UNSET,
    Group,
    GroupWithUsage,
    normalize_group_color,
    normalize_group_description,
    normalize_group_name,
)
from rag_brain.domain.entities.note import DocumentSourceType, Note
from rag_brain.domain.exceptions import (
    GroupAlreadyExistsError,
    GroupNotFoundError,
    InvalidGroupError,
    ProtectedGroupError,
)
from rag_brain.domain.services.markdown_frontmatter import parse_frontmatter
from rag_brain.infrastructure.parsers.document_parsers import DocumentParserRegistry
from rag_brain.infrastructure.storage.local_import_storage import LocalImportStorage
from rag_brain.infrastructure.storage.local_note_storage import LocalMarkdownNoteStorage
from rag_brain.presentation.main import create_app
from rag_brain.presentation.routers.groups import (
    create_group,
    delete_group,
    list_groups,
    update_group,
)
from rag_brain.presentation.schemas.groups import CreateGroupRequest, UpdateGroupRequest


class _FakeNoteRepo:
    def __init__(self) -> None:
        self._items: dict[str, Note] = {}

    def save(self, note: Note) -> Note:
        self._items[note.id] = note
        return note

    def get_by_id(self, note_id: str) -> Note | None:
        return self._items.get(note_id)

    def list_all(
        self,
        *,
        group_name: str | None = None,
        tag: str | None = None,
    ) -> list[Note]:
        rows = list(self._items.values())
        if group_name is not None:
            rows = [n for n in rows if n.group_name == group_name]
        if tag is not None:
            rows = [n for n in rows if tag in n.tags]
        return rows

    def delete(self, note_id: str) -> bool:
        return self._items.pop(note_id, None) is not None


class _FakeGroupRepo:
    def __init__(self, note_repo: _FakeNoteRepo | None = None) -> None:
        self._items: dict[str, Group] = {}
        self._note_repo = note_repo
        self.renamed_calls: list[tuple[str, str]] = []

    def ensure_default_group(self) -> Group:
        existing = self.get_by_name_ci(DEFAULT_GROUP_NAME)
        if existing is not None:
            return existing
        default_group = Group.create_default()
        self._items[default_group.id] = default_group
        return default_group

    def list_all_with_counts(self) -> list[GroupWithUsage]:
        notes = self._note_repo.list_all() if self._note_repo is not None else []
        counts: dict[str, int] = {}
        for note in notes:
            key = note.group_name.lower()
            counts[key] = counts.get(key, 0) + 1
        items = [
            GroupWithUsage(group=group, document_count=counts.get(group.name.lower(), 0))
            for group in self._items.values()
        ]
        items.sort(key=lambda entry: (not entry.group.is_default, entry.group.name.lower()))
        return items

    def get_by_id(self, group_id: str) -> Group | None:
        return self._items.get(group_id)

    def get_by_name_ci(self, name: str) -> Group | None:
        key = " ".join(name.split()).strip().lower()
        for group in self._items.values():
            if group.name.lower() == key:
                return group
        return None

    def save(self, group: Group) -> Group:
        for existing in self._items.values():
            if existing.id != group.id and existing.name.lower() == group.name.lower():
                raise GroupAlreadyExistsError(existing.name)
        self._items[group.id] = group
        return group

    def update_and_rename_references(self, group: Group, old_name: str) -> tuple[Group, int]:
        saved = self.save(group)
        self.renamed_calls.append((old_name, saved.name))
        if self._note_repo is None:
            return saved, 0
        count = 0
        old_lower = " ".join(old_name.split()).strip().casefold()
        for note in list(self._note_repo.list_all()):
            if " ".join(note.group_name.split()).strip().casefold() == old_lower:
                self._note_repo.save(replace(note, group_name=saved.name))
                count += 1
        return saved, count

    def delete_and_reassign_references(
        self,
        group_id: str,
        old_name: str,
        fallback_name: str,
    ) -> int | None:
        if group_id not in self._items:
            return None
        self.renamed_calls.append((old_name, fallback_name))
        count = 0
        if self._note_repo is not None:
            old_lower = " ".join(old_name.split()).strip().casefold()
            for note in list(self._note_repo.list_all()):
                if " ".join(note.group_name.split()).strip().casefold() == old_lower:
                    self._note_repo.save(replace(note, group_name=fallback_name))
                    count += 1
        self._items.pop(group_id, None)
        return count


def test_group_domain_validation_and_updates() -> None:
    assert normalize_group_name("  System   Design  ") == "System Design"
    assert normalize_group_color(" #3B82F6 ") == "#3b82f6"
    assert normalize_group_color("   ") is None
    assert normalize_group_description("  Notes about architecture  ") == "Notes about architecture"

    with pytest.raises(InvalidGroupError):
        normalize_group_name("   ")

    with pytest.raises(InvalidGroupError):
        normalize_group_name("a" * 121)

    with pytest.raises(InvalidGroupError):
        normalize_group_color("blue")

    with pytest.raises(InvalidGroupError):
        normalize_group_color("#fff")

    with pytest.raises(InvalidGroupError):
        normalize_group_description("d" * 301)

    group = Group.create(name="Backend", color="#3B82F6", description="APIs and DBs")
    assert group.color == "#3b82f6"
    assert group.is_default is False

    kept_color = group.with_updates(description="Updated desc")
    assert kept_color.color == "#3b82f6"
    assert kept_color.description == "Updated desc"

    cleared_color = group.with_updates(color=None)
    assert cleared_color.color is None


def test_group_use_cases_crud_protection_and_markdown_cascade(tmp_path: Path) -> None:
    note_repo = _FakeNoteRepo()
    group_repo = _FakeGroupRepo(note_repo=note_repo)
    storage = LocalMarkdownNoteStorage(data_dir=tmp_path)

    list_uc = ListGroupsUseCase(group_repo)
    create_uc = CreateGroupUseCase(group_repo)
    update_uc = UpdateGroupUseCase(group_repo, note_repo, storage)
    delete_uc = DeleteGroupUseCase(group_repo, note_repo, storage)
    create_note_uc = CreateNoteUseCase(note_repo, storage, group_repository=group_repo)

    # Initial list ensures 'General' exists
    initial = list_uc.execute()
    assert len(initial) == 1
    assert initial[0].group.name == DEFAULT_GROUP_NAME
    assert initial[0].group.is_default is True

    # Create category and reject case-insensitive duplicates
    created = create_uc.execute(
        name="  System   Design ",
        color="#8B5CF6",
        description="Distributed systems notes",
    )
    assert created.group.name == "System Design"
    assert created.group.color == "#8b5cf6"
    assert created.document_count == 0

    with pytest.raises(GroupAlreadyExistsError):
        create_uc.execute(name="system design")

    # Protected 'General' cannot be renamed or deleted, but can update color/description
    general_id = initial[0].group.id
    with pytest.raises(ProtectedGroupError):
        update_uc.execute(general_id, name="Inbox")
    with pytest.raises(ProtectedGroupError):
        delete_uc.execute(general_id)

    updated_general = update_uc.execute(
        general_id,
        color="#14b8a6",
        description="Default inbox category",
    )
    assert updated_general.group.name == DEFAULT_GROUP_NAME
    assert updated_general.group.color == "#14b8a6"
    assert updated_general.group.description == "Default inbox category"

    # Assign a Markdown note + an imported document to 'System Design'
    md_note = create_note_uc.execute(
        title="CAP Theorem",
        content="# CAP\n\nTradeoffs",
        group_name="system design",  # canonicalized to "System Design"
    )
    assert md_note.group_name == "System Design"

    imported_doc = Note.create_imported(
        document_id="imp-1",
        title="Whitepaper",
        content="Imported content",
        file_path="imports/imp-1.txt",
        group_name="System Design",
    )
    note_repo.save(imported_doc)

    # Rename 'System Design' -> 'Architecture' and verify DB + .md frontmatter cascade
    renamed = update_uc.execute(
        created.group.id,
        name="Architecture",
        color=UNSET,
        description="Updated architecture category",
    )
    assert renamed.group.name == "Architecture"
    assert renamed.group.color == "#8b5cf6"
    assert renamed.document_count == 2

    reloaded_md = note_repo.get_by_id(md_note.id)
    assert reloaded_md is not None and reloaded_md.group_name == "Architecture"
    reloaded_imp = note_repo.get_by_id(imported_doc.id)
    assert reloaded_imp is not None and reloaded_imp.group_name == "Architecture"

    frontmatter, _ = parse_frontmatter(
        (tmp_path / md_note.file_path).read_text(encoding="utf-8")
    )
    assert frontmatter["group"] == "Architecture"

    # Delete 'Architecture' -> reassigns both docs to 'General' and updates .md frontmatter
    deleted = delete_uc.execute(created.group.id)
    assert deleted.deleted_name == "Architecture"
    assert deleted.reassigned_documents == 2
    assert deleted.fallback_group == DEFAULT_GROUP_NAME

    reloaded_md_after = note_repo.get_by_id(md_note.id)
    assert reloaded_md_after is not None and reloaded_md_after.group_name == DEFAULT_GROUP_NAME
    frontmatter_after, _ = parse_frontmatter(
        (tmp_path / md_note.file_path).read_text(encoding="utf-8")
    )
    assert frontmatter_after["group"] == DEFAULT_GROUP_NAME

    # Deleting missing group raises GroupNotFoundError
    with pytest.raises(GroupNotFoundError):
        delete_uc.execute("missing-id")


def test_strict_catalog_validation_on_notes_and_imports(tmp_path: Path) -> None:
    note_repo = _FakeNoteRepo()
    group_repo = _FakeGroupRepo(note_repo=note_repo)
    storage = LocalMarkdownNoteStorage(data_dir=tmp_path)
    import_storage = LocalImportStorage(data_dir=tmp_path)

    CreateGroupUseCase(group_repo).execute(name="Programming", color="#3b82f6")
    create_note_uc = CreateNoteUseCase(note_repo, storage, group_repository=group_repo)
    update_note_uc = UpdateNoteUseCase(note_repo, storage, group_repository=group_repo)
    list_notes_uc = ListNotesUseCase(note_repo, group_repository=group_repo)

    # Reject unknown group when creating note
    with pytest.raises(InvalidGroupError):
        create_note_uc.execute(title="Untracked", group_name="AdHocGroup")

    # Accept canonicalized group name
    note = create_note_uc.execute(title="Python Typing", group_name="programming")
    assert note.group_name == "Programming"

    # Reject unknown group when updating note
    with pytest.raises(InvalidGroupError):
        update_note_uc.execute(note.id, group_name="NonExistent")

    # Available groups from ListNotesUseCase include catalog groups even when empty
    CreateGroupUseCase(group_repo).execute(name="Study", color="#10b981")
    assert list_notes_uc.list_available_groups(note_repo.list_all()) == [
        "General",
        "Programming",
        "Study",
    ]

    # ImportDocumentUseCase rejects unknown group before writing any file to disk
    class _NoOpIndexUseCase(IndexDocumentUseCase):
        def __init__(self) -> None:
            pass

    import_uc = ImportDocumentUseCase(
        parser=DocumentParserRegistry(),
        import_storage=import_storage,
        note_repository=note_repo,
        index_use_case=_NoOpIndexUseCase(),
        group_repository=group_repo,
    )
    with pytest.raises(InvalidGroupError):
        import_uc.execute(
            filename="guide.txt",
            raw_bytes=b"This document has plenty of valid text content for testing.",
            group_name="UnknownImportGroup",
            auto_index=False,
        )
    assert list((tmp_path / "imports").glob("*")) == [] if (tmp_path / "imports").exists() else True

    imported = import_uc.execute(
        filename="guide.txt",
        raw_bytes=b"This document has plenty of valid text content for testing.",
        group_name="programming",
        auto_index=False,
    )
    assert imported.document.group_name == "Programming"
    assert imported.document.source_type == DocumentSourceType.IMPORT


def test_groups_openapi_routes_handlers_and_router_lifecycle(tmp_path: Path) -> None:
    app = create_app()
    paths = app.openapi()["paths"]
    assert "/api/v1/groups" in paths
    assert {"get", "post"}.issubset(paths["/api/v1/groups"].keys())
    assert "/api/v1/groups/{group_id}" in paths
    assert {"put", "delete"}.issubset(paths["/api/v1/groups/{group_id}"].keys())

    assert GroupNotFoundError in app.exception_handlers
    assert GroupAlreadyExistsError in app.exception_handlers
    assert InvalidGroupError in app.exception_handlers
    assert ProtectedGroupError in app.exception_handlers

    note_repo = _FakeNoteRepo()
    group_repo = _FakeGroupRepo(note_repo=note_repo)
    storage = LocalMarkdownNoteStorage(data_dir=tmp_path)

    list_uc = ListGroupsUseCase(group_repo)
    create_uc = CreateGroupUseCase(group_repo)
    update_uc = UpdateGroupUseCase(group_repo, note_repo, storage)
    delete_uc = DeleteGroupUseCase(group_repo, note_repo, storage)

    created = create_group(
        payload=CreateGroupRequest(name="DevOps", color="#f59e0b", description="Containers"),
        use_case=create_uc,
    )
    assert created.name == "DevOps"
    assert created.color == "#f59e0b"

    # Partial update omitting color keeps existing color
    updated_desc = update_group(
        group_id=created.id,
        payload=UpdateGroupRequest(description="Docker & CI"),
        use_case=update_uc,
    )
    assert updated_desc.color == "#f59e0b"
    assert updated_desc.description == "Docker & CI"

    # Explicit color=None clears the custom color
    cleared = update_group(
        group_id=created.id,
        payload=UpdateGroupRequest(color=None),
        use_case=update_uc,
    )
    assert cleared.color is None

    listed = list_groups(use_case=list_uc)
    assert listed.total == 2
    assert [item.name for item in listed.items] == ["General", "DevOps"]

    deleted = delete_group(group_id=created.id, use_case=delete_uc)
    assert deleted.deleted_name == "DevOps"
    assert deleted.fallback_group == "General"


def test_backup_export_and_legacy_import_compat_with_groups_table() -> None:
    class _FakeBackupData:
        def __init__(self, snapshot: dict[str, object]) -> None:
            self.snapshot = snapshot
            self.restored: dict[str, object] | None = None

        def export_logical_snapshot(self) -> dict[str, object]:
            return self.snapshot

        def restore_logical_snapshot(self, snapshot: dict[str, object]) -> dict[str, int]:
            self.restored = snapshot
            return {"documents": len(snapshot.get("documents", []))}  # type: ignore[arg-type]

    class _FakeBackupFiles:
        def list_user_files(self) -> list[tuple[str, bytes]]:
            return []

        def stage_user_files(self, files: list[tuple[str, bytes]]) -> int:
            return len(files)

        def commit_staged_files(self) -> None:
            return None

        def discard_staged_files(self) -> None:
            return None

    class _FakeSafetyBackup:
        def save_safety_backup(self, filename: str, zip_bytes: bytes) -> str:
            return f"backups/{filename}"

    class _NoOpReindex:
        def execute(self, *, force: bool = True):
            raise AssertionError("Reindex should not run when reindex=False")

    class _NoOpGraph:
        def execute(self):
            raise AssertionError("Graph rebuild should not run when reindex=False")

    # Legacy snapshot WITHOUT 'groups' key still restores cleanly
    legacy_snapshot: dict[str, object] = {
        "documents": [],
        "chat_conversations": [],
        "chat_messages": [],
        "study_decks": [],
        "flashcards": [],
        "flashcard_review_logs": [],
        "quiz_sessions": [],
        "quiz_attempts": [],
    }
    data_port = _FakeBackupData(legacy_snapshot)
    files_port = _FakeBackupFiles()

    bundle = ExportBackupUseCase(data_port, files_port).execute()
    result = ImportBackupUseCase(
        data_port,
        files_port,
        _NoOpReindex(),
        _NoOpGraph(),
        safety_backup_port=_FakeSafetyBackup(),
    ).execute(bundle.zip_bytes, reindex=False)
    assert result.documents_restored == 0
    assert data_port.restored is not None


def _create_sqlite_session_factory():
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker

    from rag_brain.infrastructure.db.models import (
        ChatConversationModel,
        ChatMessageModel,
        DocumentModel,
        FlashcardModel,
        FlashcardReviewLogModel,
        GraphSemanticEdgeModel,
        GroupModel,
        QuizAttemptModel,
        QuizSessionModel,
        StudyDeckModel,
    )

    engine = create_engine("sqlite:///:memory:")
    tables = [
        GroupModel.__table__,
        DocumentModel.__table__,
        ChatConversationModel.__table__,
        ChatMessageModel.__table__,
        StudyDeckModel.__table__,
        FlashcardModel.__table__,
        FlashcardReviewLogModel.__table__,
        QuizSessionModel.__table__,
        QuizAttemptModel.__table__,
        GraphSemanticEdgeModel.__table__,
    ]
    for table in tables:
        table.create(bind=engine)
    # Lightweight stand-in table so delete(DocumentChunkModel) works on SQLite in tests.
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE document_chunks (id VARCHAR(36) PRIMARY KEY)"))

    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def test_postgres_group_repository_case_insensitive_atomic_rename_and_delete() -> None:
    from datetime import UTC, datetime

    from sqlalchemy import select

    from rag_brain.infrastructure.db.models import (
        ChatConversationModel,
        DocumentModel,
        StudyDeckModel,
    )
    from rag_brain.infrastructure.db.postgres_group_repository import PostgresGroupRepository

    session_factory = _create_sqlite_session_factory()
    repo = PostgresGroupRepository(session_factory)
    repo.ensure_default_group()

    python_group = repo.save(Group.create(name="Python", color="#3b82f6", description="Core"))
    now = datetime.now(UTC)

    # Insert mixed-case legacy rows across documents, chat_conversations, and study_decks
    with session_factory() as session:
        session.add(
            DocumentModel(
                id="doc-1",
                title="Typing Guide",
                slug="typing-guide",
                source_type="note",
                file_path="notes/typing-guide-doc-1.md",
                group_name="python",
                tags=[],
                content="body",
                content_hash="hash-1",
                indexing_status="pending",
                created_at=now,
                updated_at=now,
            )
        )
        session.add(
            ChatConversationModel(
                id="chat-1",
                title="Python Q&A",
                group_filter="PYTHON",
                document_ids_filter=[],
                created_at=now,
                updated_at=now,
            )
        )
        session.add(
            StudyDeckModel(
                id="deck-1",
                title="Python Deck",
                description="",
                document_ids=[],
                group_name="  python ",
                created_at=now,
                updated_at=now,
            )
        )
        session.commit()

    listed = repo.list_all_with_counts()
    counts = {item.group.name: item.document_count for item in listed}
    assert counts["Python"] == 1

    # Atomic rename cascades case-insensitively across all 3 tables
    renamed_entity = python_group.with_updates(name="Backend")
    saved, updated_docs = repo.update_and_rename_references(renamed_entity, "Python")
    assert saved.name == "Backend"
    assert updated_docs == 1

    with session_factory() as session:
        assert session.scalar(select(DocumentModel.group_name)) == "Backend"
        assert session.scalar(select(ChatConversationModel.group_filter)) == "Backend"
        assert session.scalar(select(StudyDeckModel.group_name)) == "Backend"

    # Atomic delete reassigns all 3 tables to General
    reassigned = repo.delete_and_reassign_references(saved.id, "Backend", DEFAULT_GROUP_NAME)
    assert reassigned == 1
    assert repo.get_by_id(saved.id) is None

    with session_factory() as session:
        assert session.scalar(select(DocumentModel.group_name)) == DEFAULT_GROUP_NAME
        assert session.scalar(select(ChatConversationModel.group_filter)) == DEFAULT_GROUP_NAME
        assert session.scalar(select(StudyDeckModel.group_name)) == DEFAULT_GROUP_NAME


def test_postgres_backup_repository_groups_roundtrip_validation_and_legacy_backfill() -> None:
    from datetime import UTC, datetime

    from sqlalchemy import select

    from rag_brain.domain.exceptions import InvalidBackupArchiveError
    from rag_brain.infrastructure.db.models import DocumentModel, GroupModel
    from rag_brain.infrastructure.db.postgres_backup_repository import PostgresBackupRepository

    session_factory = _create_sqlite_session_factory()
    backup_repo = PostgresBackupRepository(session_factory)
    now_iso = datetime.now(UTC).isoformat()

    # 1. Restore with description=None and tampered is_default=True on non-General group
    counts = backup_repo.restore_logical_snapshot(
        {
            "groups": [
                {
                    "id": "grp-arch",
                    "name": "Architecture",
                    "color": "#8B5CF6",
                    "description": None,
                    "is_default": True,
                    "created_at": now_iso,
                    "updated_at": now_iso,
                }
            ],
            "documents": [
                {
                    "id": "doc-1",
                    "title": "Hexagonal",
                    "slug": "hexagonal",
                    "source_type": "note",
                    "file_path": "notes/hexagonal-doc-1.md",
                    "group_name": "  architecture ",
                    "tags": [],
                    "content": "clean",
                    "content_hash": "h1",
                    "indexing_status": "indexed",
                    "created_at": now_iso,
                    "updated_at": now_iso,
                }
            ],
        }
    )
    assert counts["groups"] == 2  # Architecture + auto-seeded General

    with session_factory() as session:
        groups = {row.name: row for row in session.scalars(select(GroupModel)).all()}
        assert "General" in groups and groups["General"].is_default is True
        assert groups["Architecture"].is_default is False
        assert groups["Architecture"].description == ""
        assert groups["Architecture"].color == "#8b5cf6"
        doc = session.scalar(select(DocumentModel))
        assert doc is not None and doc.group_name == "Architecture"

    # 2. Export snapshot includes groups cleanly
    exported = backup_repo.export_logical_snapshot()
    assert len(exported["groups"]) == 2  # type: ignore[arg-type]

    # 3. Malformed group color raises InvalidBackupArchiveError (HTTP 400, not 500)
    with pytest.raises(InvalidBackupArchiveError):
        backup_repo.restore_logical_snapshot(
            {
                "groups": [
                    {
                        "id": "grp-bad",
                        "name": "BadColor",
                        "color": "not-a-hex",
                        "description": "",
                        "is_default": False,
                        "created_at": now_iso,
                        "updated_at": now_iso,
                    }
                ]
            }
        )

    # 4. Legacy snapshot without 'groups' key seeds General and backfills document groups
    legacy_counts = backup_repo.restore_logical_snapshot(
        {
            "documents": [
                {
                    "id": "doc-legacy",
                    "title": "Legacy Note",
                    "slug": "legacy-note",
                    "source_type": "note",
                    "file_path": "notes/legacy-note.md",
                    "group_name": "  Research ",
                    "tags": [],
                    "content": "legacy",
                    "content_hash": "h2",
                    "indexing_status": "pending",
                    "created_at": now_iso,
                    "updated_at": now_iso,
                }
            ]
        }
    )
    assert legacy_counts["groups"] == 2
    with session_factory() as session:
        names = sorted(row.name for row in session.scalars(select(GroupModel)).all())
        assert names == ["General", "Research"]
        doc = session.scalar(select(DocumentModel))
        assert doc is not None and doc.group_name == "Research"
