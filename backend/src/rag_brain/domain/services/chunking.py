"""Pure structural text chunking for Markdown and plain/PDF documents.

Zero external dependencies: relies exclusively on Python standard library.
"""

from __future__ import annotations

import re

from rag_brain.domain.entities.chunk import ChunkDraft
from rag_brain.domain.exceptions import DomainError

_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
_EXCESS_BLANK_LINES_RE = re.compile(r"\n{3,}")
_MAX_SECTION_TITLE_LEN = 255


def estimate_tokens(text: str) -> int:
    """Deterministic lightweight token estimate (~4 characters per token)."""
    stripped = text.strip()
    if not stripped:
        return 1
    return max(1, (len(stripped) + 3) // 4)


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _extract_overlap_tail(text: str, overlap_chars: int) -> str:
    """Return up to `overlap_chars` trailing characters snapped to a word boundary."""
    if overlap_chars <= 0 or not text:
        return ""
    if len(text) <= overlap_chars:
        return text.strip()
    tail = text[-overlap_chars:]
    first_space = tail.find(" ")
    if 0 < first_space < len(tail) - 1:
        tail = tail[first_space + 1 :]
    return tail.strip()


def _split_long_block(block: str, max_chars: int, overlap_chars: int) -> list[str]:
    """Split a single oversized block into slices <= max_chars with overlap."""
    cleaned = block.strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    pieces: list[str] = []
    start = 0
    total = len(cleaned)

    while start < total:
        end = min(start + max_chars, total)
        if end < total:
            # Prefer breaking at a newline or space near the end of the window.
            split_at = cleaned.rfind("\n", start + max_chars // 2, end)
            if split_at == -1:
                split_at = cleaned.rfind(" ", start + max_chars // 2, end)
            if split_at > start:
                end = split_at

        piece = cleaned[start:end].strip()
        if piece:
            pieces.append(piece)

        if end >= total:
            break

        next_start = max(end - overlap_chars, start + 1)
        if next_start > start and next_start < total and cleaned[next_start - 1] not in (" ", "\n"):
            next_space = cleaned.find(" ", next_start, end)
            if next_space != -1 and next_space < end:
                next_start = next_space + 1
        start = next_start

    return pieces


def _split_markdown_paragraphs(section_text: str) -> list[str]:
    """Split Markdown text into logical paragraphs while keeping fenced code blocks intact."""
    blocks: list[str] = []
    current_lines: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line in section_text.split("\n"):
        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            current_lines.append(line)
            continue

        if not in_fence and not line.strip():
            if current_lines:
                block = "\n".join(current_lines).strip()
                if block:
                    blocks.append(block)
                current_lines = []
        else:
            current_lines.append(line)

    if current_lines:
        block = "\n".join(current_lines).strip()
        if block:
            blocks.append(block)

    return blocks


def _pack_paragraphs(
    paragraphs: list[str],
    *,
    max_chars: int,
    overlap_chars: int,
) -> list[str]:
    """Combine paragraphs into chunks <= max_chars with controlled overlap."""
    chunks: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current.strip():
            chunks.append(current.strip())
        current = ""

    for paragraph in paragraphs:
        para = paragraph.strip()
        if not para:
            continue

        if len(para) > max_chars:
            if current:
                flush()
            sub_chunks = _split_long_block(para, max_chars=max_chars, overlap_chars=overlap_chars)
            chunks.extend(sub_chunks)
            continue

        if not current:
            current = para
            continue

        candidate = f"{current}\n\n{para}"
        if len(candidate) <= max_chars:
            current = candidate
            continue

        previous_chunk = current
        flush()

        overlap = _extract_overlap_tail(previous_chunk, overlap_chars)
        if overlap and len(overlap) + 2 + len(para) <= max_chars:
            current = f"{overlap}\n\n{para}"
        else:
            current = para

    flush()
    return chunks


def _split_markdown_sections(text: str) -> list[tuple[str, str]]:
    """Split Markdown text into (section_title, body_text) pairs ignoring fenced code blocks."""
    sections: list[tuple[str, str]] = []
    heading_stack: list[tuple[int, str]] = []
    current_title = ""
    current_lines: list[str] = []

    in_fence = False
    fence_char = ""
    fence_len = 0

    for line in text.split("\n"):
        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            current_lines.append(line)
            continue

        if not in_fence:
            heading_match = _HEADING_RE.match(line)
            if heading_match:
                body = "\n".join(current_lines).strip()
                if body:
                    sections.append((current_title, body))
                current_lines = []

                level = len(heading_match.group(1))
                heading_text = heading_match.group(2).strip()
                while heading_stack and heading_stack[-1][0] >= level:
                    heading_stack.pop()
                heading_stack.append((level, heading_text))
                joined = " > ".join(item[1] for item in heading_stack)
                current_title = joined[:_MAX_SECTION_TITLE_LEN]
                continue

        current_lines.append(line)

    trailing_body = "\n".join(current_lines).strip()
    if trailing_body:
        sections.append((current_title, trailing_body))

    return sections


def chunk_document_text(
    text: str,
    *,
    is_markdown: bool = True,
    max_chars: int = 1200,
    overlap_chars: int = 180,
) -> list[ChunkDraft]:
    """Split a document into structured ChunkDraft objects ready for embedding.

    - Markdown mode (`is_markdown=True`): splits by ATX headings (`#`..`####`)
      while ignoring headings inside fenced code blocks, preserving section
      context and splitting oversized sections by paragraphs with overlap.
    - Plain/PDF mode (`is_markdown=False`): normalizes excessive blank lines
      and splits by paragraphs with controlled overlap.
    """
    if max_chars <= 0:
        raise DomainError("max_chars must be positive.")
    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise DomainError("overlap_chars must be >= 0 and strictly less than max_chars.")

    normalized = _normalize_newlines(text).strip()
    if not normalized:
        return []

    drafts: list[ChunkDraft] = []
    chunk_index = 0

    if is_markdown:
        sections = _split_markdown_sections(normalized)
        for section_title, section_body in sections:
            paragraphs = _split_markdown_paragraphs(section_body)
            packed = _pack_paragraphs(
                paragraphs,
                max_chars=max_chars,
                overlap_chars=overlap_chars,
            )
            for content in packed:
                drafts.append(
                    ChunkDraft(
                        chunk_index=chunk_index,
                        section_title=section_title,
                        content=content,
                        token_estimate=estimate_tokens(content),
                    )
                )
                chunk_index += 1
        return drafts

    cleaned_plain = "\n".join(line.rstrip() for line in normalized.split("\n"))
    cleaned_plain = _EXCESS_BLANK_LINES_RE.sub("\n\n", cleaned_plain).strip()
    paragraphs = [part.strip() for part in cleaned_plain.split("\n\n") if part.strip()]
    packed = _pack_paragraphs(
        paragraphs,
        max_chars=max_chars,
        overlap_chars=overlap_chars,
    )
    for content in packed:
        drafts.append(
            ChunkDraft(
                chunk_index=chunk_index,
                section_title="",
                content=content,
                token_estimate=estimate_tokens(content),
            )
        )
        chunk_index += 1

    return drafts
