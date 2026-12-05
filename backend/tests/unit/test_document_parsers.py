"""Unit tests for document parsers (.md, .txt, in-memory .pdf, .docx) and LocalImportStorage."""

from __future__ import annotations

import io
from pathlib import Path

import docx
import pymupdf
import pytest

from rag_brain.domain.exceptions import (
    EmptyDocumentContentError,
    InvalidNoteError,
    UnsupportedFileFormatError,
)
from rag_brain.infrastructure.parsers.document_parsers import (
    DocumentParserRegistry,
    DocxParser,
)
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


def _build_in_memory_docx(
    paragraphs: list[str],
    tables: list[list[list[str]]] | None = None,
) -> bytes:
    document = docx.Document()
    for text in paragraphs:
        document.add_paragraph(text)
    for table_rows in tables or []:
        if not table_rows:
            continue
        col_count = max(len(row) for row in table_rows)
        table = document.add_table(rows=len(table_rows), cols=col_count)
        for r_idx, row in enumerate(table_rows):
            for c_idx, cell_text in enumerate(row):
                table.cell(r_idx, c_idx).text = cell_text
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_parser_extracts_markdown_and_plain_text_with_encoding_fallback() -> None:
    registry = DocumentParserRegistry()
    assert {".md", ".txt", ".pdf", ".docx"}.issubset(registry.supported_extensions())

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


def test_parser_extracts_real_in_memory_docx_paragraphs_and_tables() -> None:
    registry = DocumentParserRegistry()
    docx_bytes = _build_in_memory_docx(
        paragraphs=[
            "Hexagonal Architecture Overview",
            "",
            "Domain ports stay decoupled from infrastructure adapters.",
        ],
        tables=[
            [
                ["Layer", "Responsibility"],
                ["Domain", "Pure business rules and protocols"],
                ["Infrastructure", "PostgreSQL, pgvector, and OpenAI SDK"],
            ]
        ],
    )

    extracted = registry.extract_text("architecture.docx", docx_bytes)

    assert "Hexagonal Architecture Overview" in extracted
    assert "Domain ports stay decoupled from infrastructure adapters." in extracted
    assert "Layer | Responsibility" in extracted
    assert "Domain | Pure business rules and protocols" in extracted
    assert "Infrastructure | PostgreSQL, pgvector, and OpenAI SDK" in extracted


def test_docx_parser_handles_blank_and_corrupt_archives() -> None:
    parser = DocxParser()
    blank_docx = _build_in_memory_docx(paragraphs=["", "   "])
    assert parser.extract(blank_docx, "empty.docx") == ""

    with pytest.raises(EmptyDocumentContentError):
        parser.extract(b"not-a-valid-docx-zip", "corrupt.docx")

    with pytest.raises(EmptyDocumentContentError):
        parser.extract(b"", "zero.docx")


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
