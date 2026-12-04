"""Content-signature checks for media accepted by the channel workflow.

These checks identify the declared container/file type from its leading bytes.
They do not replace full decoding or malware scanning.
"""
from __future__ import annotations

from pathlib import Path


_SIGNATURES = {
    ".jpg": ("image/jpeg", lambda data: data.startswith(b"\xff\xd8\xff")),
    ".jpeg": ("image/jpeg", lambda data: data.startswith(b"\xff\xd8\xff")),
    ".png": ("image/png", lambda data: data.startswith(b"\x89PNG\r\n\x1a\n")),
    ".webp": ("image/webp", lambda data: (
        len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP"
    )),
    ".gif": ("image/gif", lambda data: data.startswith((b"GIF87a", b"GIF89a"))),
    ".mp4": ("video/mp4", lambda data: len(data) >= 12 and data[4:8] == b"ftyp"),
    ".pdf": ("application/pdf", lambda data: data.startswith(b"%PDF-")),
}


def detect_media_mime(filename: str | Path, payload: bytes) -> str | None:
    """Return a supported MIME type only when extension and file signature agree."""
    if not isinstance(payload, bytes):
        return None
    suffix = Path(filename).suffix.lower()
    entry = _SIGNATURES.get(suffix)
    if entry is None:
        return None
    mime, signature_matches = entry
    return mime if signature_matches(payload) else None
