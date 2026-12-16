"""Bounded reading of multipart uploads so oversized files never fully reach memory."""

from __future__ import annotations

from fastapi import UploadFile

from rag_brain.domain.exceptions import PayloadTooLargeError

_CHUNK_BYTES = 1024 * 1024
_BYTES_PER_MB = 1024 * 1024


def megabytes(value: int) -> int:
    """Convert a megabyte setting into bytes."""
    return value * _BYTES_PER_MB


async def read_upload_limited(upload: UploadFile, max_bytes: int) -> bytes:
    """Read an upload in chunks and stop as soon as it grows beyond `max_bytes`."""
    buffer = bytearray()
    while chunk := await upload.read(_CHUNK_BYTES):
        buffer.extend(chunk)
        if len(buffer) > max_bytes:
            raise PayloadTooLargeError(
                f"'{upload.filename or 'upload'}' exceeds the {max_bytes} byte upload limit."
            )
    return bytes(buffer)
