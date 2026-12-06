"""Bounded media signature, container and still-image decoding checks.

Image files are decoded within explicit pixel/frame budgets before storage or upload.
MP4/PDF receive lightweight structural checks, not full decoding or malware scanning.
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


def _validate_mp4_container(payload: bytes) -> None:
    """Check top-level ISO-BMFF box boundaries and essential playable-media boxes."""
    offset = 0
    box_types: list[bytes] = []
    while offset < len(payload):
        remaining = len(payload) - offset
        if remaining < 8 or len(box_types) >= 4096:
            raise MediaValidationError("ساختار جعبه‌های MP4 ناقص یا بیش از حد پیچیده است.")
        size = int.from_bytes(payload[offset:offset + 4], "big")
        box_type = payload[offset + 4:offset + 8]
        header_size = 8
        if size == 1:
            if remaining < 16:
                raise MediaValidationError("سرآیند اندازه‌گسترش‌یافته MP4 ناقص است.")
            size = int.from_bytes(payload[offset + 8:offset + 16], "big")
            header_size = 16
        elif size == 0:
            size = remaining
        if size < header_size or size > remaining:
            raise MediaValidationError("اندازه یکی از جعبه‌های MP4 خارج از محدوده فایل است.")
        if box_type == b"ftyp" and size < header_size + 8:
            raise MediaValidationError("جعبه ftyp در MP4 اطلاعات برند کافی ندارد.")
        if box_type in {b"mdat", b"moov", b"moof"} and size <= header_size:
            raise MediaValidationError("یکی از جعبه‌های اصلی MP4 خالی است.")
        box_types.append(box_type)
        offset += size
    if offset != len(payload):
        raise MediaValidationError("پایان ساختار MP4 با اندازه فایل سازگار نیست.")
    if b"ftyp" not in box_types[:4] or b"mdat" not in box_types:
        raise MediaValidationError("جعبه شناسایی یا داده رسانه‌ای MP4 پیدا نشد.")
    if b"moov" not in box_types:
        raise MediaValidationError(
            "ساختار MP4 فاقد جعبه moov برای فراداده و فهرست ترک‌های رسانه است."
        )


def _validate_pdf_container(payload: bytes) -> None:
    """Check the terminal markers of a PDF without claiming to parse its objects."""
    if len(payload) < 20:
        raise MediaValidationError("فایل PDF برای داشتن ساختار کامل بیش از حد کوتاه است.")
    tail = payload[-4096:]
    if b"startxref" not in tail or b"%%EOF" not in tail[-2048:]:
        raise MediaValidationError("نشانگرهای پایانی PDF ناقص‌اند؛ احتمالاً فایل بریده شده است.")


def validate_media_payload(
    filename: str | Path, payload: bytes, *, expected_mime: str | None = None
) -> str:
    """Validate signatures, basic video/document containers and bounded images.

    MP4/PDF receive lightweight structural checks, not full decoding or malware
    scanning. Callers separately enforce file-size, approved-hash, destination
    and owner-consent controls.
    """
    mime = detect_media_mime(filename, payload)
    if mime is None:
        raise MediaValidationError(
            "قالب رسانه پشتیبانی نمی‌شود یا محتوای واقعی فایل با پسوند آن سازگار نیست."
        )
    if expected_mime is not None and mime != expected_mime:
        raise MediaValidationError("نوع واقعی رسانه با MIME ثبت‌شده یکسان نیست.")
    if mime == "video/mp4":
        _validate_mp4_container(payload)
        return mime
    if mime == "application/pdf":
        _validate_pdf_container(payload)
        return mime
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
