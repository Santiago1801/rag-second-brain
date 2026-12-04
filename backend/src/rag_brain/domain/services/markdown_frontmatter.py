"""Pure stdlib YAML frontmatter serializer/parser and wikilink extractor."""

from __future__ import annotations

import json
import re

from rag_brain.domain.entities.note import Note

_SAFE_YAML_SCALAR_RE = re.compile(r"^[A-Za-z0-9._/@+\- ]+$")
_YAML_RESERVED = {"true", "false", "null", "yes", "no", "on", "off", "~"}
_NUMERIC_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
_FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
_WIKILINK_RE = re.compile(r"\[\[([^\[\]\r\n]+)\]\]")


def _format_yaml_scalar(value: str) -> str:
    """Format a scalar string safely for YAML 1.2 without external libraries."""
    if (
        value
        and value == value.strip()
        and _SAFE_YAML_SCALAR_RE.match(value)
        and value.lower() not in _YAML_RESERVED
        and not _NUMERIC_RE.match(value)
    ):
        return value
    return json.dumps(value, ensure_ascii=False)


def _parse_yaml_scalar(raw_value: str) -> str:
    """Decode a YAML scalar string produced by _format_yaml_scalar or hand-edited files."""
    stripped = raw_value.strip()
    if not stripped:
        return ""
    if len(stripped) >= 2 and stripped[0] == '"' and stripped[-1] == '"':
        try:
            decoded = json.loads(stripped)
            if isinstance(decoded, str):
                return decoded
        except json.JSONDecodeError:
            return stripped[1:-1]
    if len(stripped) >= 2 and stripped[0] == "'" and stripped[-1] == "'":
        return stripped[1:-1].replace("''", "'")
    return stripped


def _parse_inline_list(raw_value: str) -> list[str]:
    """Parse an inline YAML list like `[a, "b: c"]`."""
    inner = raw_value.strip()[1:-1].strip()
    if not inner:
        return []

    items: list[str] = []
    current: list[str] = []
    in_quotes: str | None = None
    escaped = False

    for ch in inner:
        if escaped:
            current.append(ch)
            escaped = False
            continue
        if in_quotes == '"' and ch == "\\":
            current.append(ch)
            escaped = True
            continue
        if in_quotes:
            current.append(ch)
            if ch == in_quotes:
                in_quotes = None
            continue
        if ch in ('"', "'"):
            in_quotes = ch
            current.append(ch)
        elif ch == ",":
            token = _parse_yaml_scalar("".join(current))
            if token:
                items.append(token)
            current = []
        else:
            current.append(ch)

    trailing = _parse_yaml_scalar("".join(current))
    if trailing:
        items.append(trailing)
    return items


def render_markdown_with_frontmatter(note: Note) -> str:
    """Serialize a Note entity into a Markdown document with YAML frontmatter."""
    lines: list[str] = [
        "---",
        f"id: {_format_yaml_scalar(note.id)}",
        f"title: {_format_yaml_scalar(note.title)}",
        f"group: {_format_yaml_scalar(note.group_name)}",
    ]

    if note.tags:
        lines.append("tags:")
        for tag in note.tags:
            lines.append(f"  - {_format_yaml_scalar(tag)}")
    else:
        lines.append("tags: []")

    lines.extend(
        [
            f"created_at: {_format_yaml_scalar(note.created_at.isoformat())}",
            f"updated_at: {_format_yaml_scalar(note.updated_at.isoformat())}",
            "---",
        ]
    )

    frontmatter_block = "\n".join(lines)
    if note.content:
        return f"{frontmatter_block}\n\n{note.content}"
    return f"{frontmatter_block}\n"


def parse_frontmatter(raw: str) -> tuple[dict[str, object], str]:
    """Parse YAML frontmatter and return (metadata_dict, markdown_body)."""
    normalized = raw.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return {}, raw

    lines = normalized.split("\n")
    closing_index: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            closing_index = idx
            break

    if closing_index is None:
        return {}, raw

    metadata: dict[str, object] = {}
    current_list_key: str | None = None

    for line in lines[1:closing_index]:
        if not line.strip():
            continue

        stripped_left = line.lstrip()
        if current_list_key is not None and stripped_left.startswith("- "):
            item_value = _parse_yaml_scalar(stripped_left[2:])
            existing_list = metadata.get(current_list_key)
            if isinstance(existing_list, list):
                existing_list.append(item_value)
            continue

        current_list_key = None
        if ":" not in line:
            continue

        key, raw_val = line.split(":", 1)
        clean_key = key.strip()
        if not clean_key:
            continue

        val = raw_val.strip()
        if val == "":
            metadata[clean_key] = []
            current_list_key = clean_key
        elif val == "[]":
            metadata[clean_key] = []
        elif val.startswith("[") and val.endswith("]"):
            metadata[clean_key] = _parse_inline_list(val)
        else:
            metadata[clean_key] = _parse_yaml_scalar(val)

    body_lines = lines[closing_index + 1 :]
    if body_lines and body_lines[0] == "":
        body_lines = body_lines[1:]
    body = "\n".join(body_lines)
    return metadata, body


def extract_wikilinks(markdown: str) -> tuple[str, ...]:
    """Extract unique `[[Target]]` or `[[Target|Alias]]` links in order of appearance."""
    cleaned_markdown = _FENCED_CODE_RE.sub("", markdown)
    seen: set[str] = set()
    links: list[str] = []

    for match in _WIKILINK_RE.finditer(cleaned_markdown):
        raw_target = match.group(1)
        target = raw_target.split("|", 1)[0].strip()
        if target and target not in seen:
            seen.add(target)
            links.append(target)

    return tuple(links)
