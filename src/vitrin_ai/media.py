"""Bounded media signature and still-image decoding checks.

Image files are decoded within explicit pixel/frame budgets before storage or upload.
MP4 and PDF remain signature-checked only; this is not malware scanning.
"""
from __future__ import annotations

import io
import warnings
from pathlib import Path

from PIL import Image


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
_IMAGE_FORMATS = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/webp": "WEBP",
    "image/gif": "GIF",
}
MAX_IMAGE_PIXELS = 12_000_000
MAX_IMAGE_FRAMES = 120
MAX_ANIMATED_TOTAL_PIXELS = 60_000_000


class MediaValidationError(ValueError):
    """A supported media file failed bounded signature or decoding checks."""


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


def validate_media_payload(
    filename: str | Path, payload: bytes, *, expected_mime: str | None = None
) -> str:
    """Validate signatures and fully decode bounded still/animated image frames.

    MP4/PDF receive signature checks only. Callers separately enforce file-size,
    approved-hash, destination and owner-consent controls.
    """
    mime = detect_media_mime(filename, payload)
    if mime is None:
        raise MediaValidationError(
            "قالب رسانه پشتیبانی نمی‌شود یا محتوای واقعی فایل با پسوند آن سازگار نیست."
        )
    if expected_mime is not None and mime != expected_mime:
        raise MediaValidationError("نوع واقعی رسانه با MIME ثبت‌شده یکسان نیست.")
    expected_format = _IMAGE_FORMATS.get(mime)
    if expected_format is None:
        return mime

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(payload)) as image:
                if image.format != expected_format:
                    raise MediaValidationError(
                        "قالب رمزگشایی‌شده تصویر با امضای فایل یکسان نیست."
                    )
                frame_count = int(getattr(image, "n_frames", 1))
                if frame_count < 1 or frame_count > MAX_IMAGE_FRAMES:
                    raise MediaValidationError(
                        "تعداد فریم‌های تصویر متحرک از سقف ۱۲۰ فریم بیشتر است."
                    )
                total_pixels = 0
                for frame_index in range(frame_count):
                    image.seek(frame_index)
                    width, height = image.size
                    pixels = width * height
                    if width <= 0 or height <= 0 or pixels > MAX_IMAGE_PIXELS:
                        raise MediaValidationError(
                            "ابعاد هر فریم تصویر باید حداکثر ۱۲ مگاپیکسل باشد."
                        )
                    total_pixels += pixels
                    if total_pixels > MAX_ANIMATED_TOTAL_PIXELS:
                        raise MediaValidationError(
                            "حجم رمزگشایی مجموع فریم‌ها از بودجه امن ۶۰ مگاپیکسل بیشتر است."
                        )
                    image.load()
    except MediaValidationError:
        raise
    except Exception as exc:
        raise MediaValidationError(
            "فایل تصویر با وجود امضای ظاهراً معتبر، کامل و سالم رمزگشایی نشد."
        ) from exc
    return mime
