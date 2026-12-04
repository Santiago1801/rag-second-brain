"""Unit tests for document parsers (.md, .txt, in-memory .pdf) and LocalImportStorage."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from rag_brain.domain.exceptions import InvalidNoteError, UnsupportedFileFormatError
from rag_brain.infrastructure.parsers.document_parsers import DocumentParserRegistry
from rag_brain.infrastructure.storage.local_import_storage import LocalImportStorage


def _build_in_memory_pdf(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    try:
        for text in pages:
            page = doc.new_page()
            if text:
                page.insert_text((72, 72), text)
        return bytes(doc.tobytes())
    finally:
        doc.close()


def test_parser_extracts_markdown_and_plain_text_with_encoding_fallback() -> None:
    registry = DocumentParserRegistry()
    assert {".md", ".txt", ".pdf"}.issubset(registry.supported_extensions())

    md_bytes = "# Second Brain\n\nNotas con acentos: áéíóú ñ.".encode()
    assert "Notas con acentos: áéíóú ñ." in registry.extract_text("notes.md", md_bytes)

    latin1_bytes = "Texto en español con codificación clásica: café".encode("latin-1")
    extracted = registry.extract_text("legacy.txt", latin1_bytes)
    assert "café" in extracted


def test_parser_extracts_real_in_memory_pdf_pages() -> None:
    registry = DocumentParserRegistry()
    pdf_bytes = _build_in_memory_pdf(
        [
            "Page one discusses pgvector cosine similarity.",
            "Page two explains PostgreSQL tsvector GIN indexing.",
        ]
    )

    extracted = registry.extract_text("study-guide.pdf", pdf_bytes)

    assert "pgvector cosine similarity" in extracted
    assert "tsvector GIN indexing" in extracted


def test_parser_returns_empty_string_for_blank_pdf_and_rejects_unknown_format() -> None:
    registry = DocumentParserRegistry()
    blank_pdf = _build_in_memory_pdf([""])

    assert registry.extract_text("scanned.pdf", blank_pdf).strip() == ""

    with pytest.raises(UnsupportedFileFormatError):
        registry.extract_text("archive.zip", b"PK\x03\x04")


def test_local_import_storage_saves_deletes_and_blocks_traversal(tmp_path: Path) -> None:
    storage = LocalImportStorage(data_dir=tmp_path)
    payload = b"Sample imported document contents."

    rel_path = storage.save_import("abcd1234-ef56", "My Study Guide.pdf", payload)
    assert rel_path == "imports/my-study-guide-abcd1234.pdf"
    assert (tmp_path / rel_path).read_bytes() == payload

    storage.delete_import(rel_path)
    assert not (tmp_path / rel_path).exists()

    for unsafe in ("../escape.pdf", "/etc/passwd", "notes/other.md", "imports/../../escape.pdf"):
        with pytest.raises(InvalidNoteError):
            storage.delete_import(unsafe)
