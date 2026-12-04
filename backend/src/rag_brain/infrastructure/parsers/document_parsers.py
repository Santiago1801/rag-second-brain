"""Open/Closed document parser registry for `.md`, `.txt`, and `.pdf` files.

Uses PyMuPDF (`fitz`) directly without LangChain or LlamaIndex wrappers.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import PurePosixPath

import pymupdf

from rag_brain.domain.exceptions import EmptyDocumentContentError, UnsupportedFileFormatError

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


class DocumentParserRegistry:
    """Extensible DocumentParserPort mapping lowercase extensions to parser functions (OCP)."""

    def __init__(self, parsers: dict[str, ParserFn] | None = None) -> None:
        self._parsers: dict[str, ParserFn] = {}
        if parsers is None:
            self.register(".md", _decode_text_bytes)
            self.register(".txt", _decode_text_bytes)
            self.register(".pdf", _extract_pdf_text)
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
