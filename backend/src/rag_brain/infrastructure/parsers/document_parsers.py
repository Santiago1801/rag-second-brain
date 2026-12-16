"""Open/Closed document parser registry for `.md`, `.txt`, `.pdf`, and `.docx` files.

Uses PyMuPDF (`fitz`) and `python-docx` directly without LangChain or LlamaIndex wrappers.
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Callable
from pathlib import PurePosixPath

import docx
import pymupdf

from rag_brain.domain.exceptions import (
    EmptyDocumentContentError,
    PayloadTooLargeError,
    UnsupportedFileFormatError,
)

DEFAULT_DOCX_MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024

ParserFn = Callable[[bytes, str], str]


def _decode_text_bytes(raw_bytes: bytes, _filename: str) -> str:
    """Decode Markdown or plain text bytes with clean encoding fallback."""
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def _extract_pdf_text(raw_bytes: bytes, filename: str) -> str:
    """Extract text page by page from a PDF byte stream using PyMuPDF."""
    if not raw_bytes:
        raise EmptyDocumentContentError(filename)

    try:
        doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
    except Exception as exc:
        raise EmptyDocumentContentError(filename) from exc

    try:
        pages: list[str] = []
        for page in doc:
            page_text = str(page.get_text("text")).strip()
            if page_text:
                pages.append(page_text)
        return "\n\n".join(pages)
    finally:
        doc.close()


class DocxParser:
    """Extract non-empty paragraphs and table rows from `.docx` byte streams."""

    def __init__(
        self,
        max_uncompressed_bytes: int = DEFAULT_DOCX_MAX_UNCOMPRESSED_BYTES,
    ) -> None:
        self._max_uncompressed_bytes = max_uncompressed_bytes

    def _enforce_uncompressed_limit(self, raw_bytes: bytes, filename: str) -> None:
        """A `.docx` is a ZIP: reject zip bombs before python-docx decompresses it."""
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as archive:
                total = sum(info.file_size for info in archive.infolist())
        except zipfile.BadZipFile as exc:
            raise EmptyDocumentContentError(filename) from exc
        if total > self._max_uncompressed_bytes:
            raise PayloadTooLargeError(
                f"'{filename}' expands to {total} bytes; "
                f"the limit is {self._max_uncompressed_bytes} bytes."
            )

    def extract(self, raw_bytes: bytes, filename: str) -> str:
        """Parse a `.docx` file from bytes into clean plain-text blocks."""
        if not raw_bytes:
            raise EmptyDocumentContentError(filename)

        self._enforce_uncompressed_limit(raw_bytes, filename)
        try:
            document = docx.Document(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise EmptyDocumentContentError(filename) from exc

        blocks: list[str] = []
        for paragraph in document.paragraphs:
            text = paragraph.text.strip()
            if text:
                blocks.append(text)

        for table in document.tables:
            row_lines: list[str] = []
            for row in table.rows:
                cell_texts: list[str] = []
                for cell in row.cells:
                    cleaned = " ".join(cell.text.split())
                    if cleaned and (not cell_texts or cell_texts[-1] != cleaned):
                        cell_texts.append(cleaned)
                if cell_texts:
                    row_lines.append(" | ".join(cell_texts))
            if row_lines:
                blocks.append("\n".join(row_lines))

        return "\n\n".join(blocks)

    def __call__(self, raw_bytes: bytes, filename: str) -> str:
        return self.extract(raw_bytes, filename)


class DocumentParserRegistry:
    """Extensible DocumentParserPort mapping lowercase extensions to parser functions (OCP)."""

    def __init__(self, parsers: dict[str, ParserFn] | None = None) -> None:
        self._parsers: dict[str, ParserFn] = {}
        if parsers is None:
            self.register(".md", _decode_text_bytes)
            self.register(".txt", _decode_text_bytes)
            self.register(".pdf", _extract_pdf_text)
            self.register(".docx", DocxParser())
        else:
            for ext, fn in parsers.items():
                self.register(ext, fn)

    def register(self, extension: str, parser_fn: ParserFn) -> None:
        """Register or override a parser for a lowercase dotted extension."""
        normalized = extension.strip().lower()
        if not normalized.startswith("."):
            normalized = f".{normalized}"
        self._parsers[normalized] = parser_fn

    def supported_extensions(self) -> frozenset[str]:
        return frozenset(self._parsers.keys())

    def extract_text(self, filename: str, raw_bytes: bytes) -> str:
        normalized = filename.replace("\\", "/").strip()
        extension = PurePosixPath(normalized).suffix.lower()
        parser = self._parsers.get(extension)
        if parser is None:
            raise UnsupportedFileFormatError(extension, tuple(sorted(self._parsers.keys())))
        return parser(raw_bytes, filename)
