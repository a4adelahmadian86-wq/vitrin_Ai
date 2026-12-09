"""Bounded media signature, container and still-image decoding checks.

Image files are decoded within explicit pixel/frame budgets before storage or upload.
MP4/PDF receive bounded ISO-BMFF box and PDF xref-pointer checks, not full decoding or malware scanning.
"""
from __future__ import annotations

import io
import re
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
    """Validate a bounded classic-xref revision chain; reject unsupported xref streams."""
    if len(payload) < 20:
        raise MediaValidationError("فایل PDF برای داشتن ساختار کامل بیش از حد کوتاه است.")
    tail = payload[-4096:]
    eof_at = tail.rfind(b"%%EOF")
    startxref_at = tail.rfind(b"startxref", 0, eof_at if eof_at >= 0 else len(tail))
    if eof_at < 0 or eof_at < len(tail) - 2048 or startxref_at < 0:
        raise MediaValidationError("نشانگرهای پایانی PDF ناقص‌اند؛ احتمالاً فایل بریده شده است.")
    offset_text = tail[startxref_at + len(b"startxref"):eof_at]
    offset_match = re.fullmatch(
        rb"[\x00\x09\x0a\x0c\x0d\x20]*(\d+)[\x00\x09\x0a\x0c\x0d\x20]*",
        offset_text,
    )
    if offset_match is None:
        raise MediaValidationError("مقدار startxref در PDF عددی یا کامل نیست.")
    xref_offset = int(offset_match.group(1))
    if xref_offset >= len(payload):
        raise MediaValidationError("نشانی startxref خارج از محدوده فایل PDF است.")
    _validate_pdf_xref_table(payload, xref_offset)


def _validate_pdf_xref_table(payload: bytes, xref_offset: int) -> None:
    """Parse classic xref tables and a bounded, cycle-free /Prev chain."""
    max_section_bytes = 2_097_152
    max_sections = 32
    visited: set[int] = set()
    first_entries: dict[int, tuple[int, bytes]] = {}
    latest_root: tuple[int, int] | None = None
    current_offset = xref_offset
    sections = 0

    def read_line(position: int, limit: int) -> tuple[bytes, int]:
        if position >= limit:
            raise MediaValidationError("سطر جدول xref در PDF ناقص است.")
        line_limit = min(limit, position + 256)
        lf = payload.find(b"\n", position, line_limit)
        cr = payload.find(b"\r", position, line_limit)
        endings = [value for value in (lf, cr) if value >= 0]
        if not endings:
            raise MediaValidationError("سطر جدول xref در PDF ناقص یا بیش از حد بلند است.")
        end = min(endings)
        line = payload[position:end]
        next_position = end + 1
        if payload[end:end + 2] == b"\r\n":
            next_position = end + 2
        return line, next_position

    while True:
        sections += 1
        if sections > max_sections or current_offset in visited:
            raise MediaValidationError("زنجیره /Prev در PDF بیش از حد بلند یا دارای چرخه است.")
        visited.add(current_offset)
        if current_offset < 0 or current_offset >= len(payload):
            raise MediaValidationError("نشانی بخش cross-reference خارج از محدوده فایل است.")
        limit = min(len(payload), current_offset + max_section_bytes)
        if not payload.startswith(b"xref", current_offset):
            raise MediaValidationError(
                "نشانی startxref به جدول xref کلاسیک اشاره نمی‌کند؛ xref-stream یا قالب cross-reference پشتیبانی‌نشده است."
            )
        if current_offset + 4 >= limit or payload[current_offset + 4:current_offset + 5] not in {
            b" ", b"\t", b"\r", b"\n"
        }:
            raise MediaValidationError("سرآیند جدول xref در PDF معتبر نیست.")
        cursor = current_offset + 4
        section_entries: dict[int, tuple[int, bytes]] = {}
        highest_object_number = -1
        saw_trailer = False

        while cursor < limit:
            line, cursor = read_line(cursor, limit)
            stripped = line.strip(b"\x00\x09\x0c\x20")
            if not stripped:
                continue
            if stripped == b"trailer":
                saw_trailer = True
                break
            subsection = re.fullmatch(rb"(\d+)[ \t]+(\d+)", stripped)
            if subsection is None:
                raise MediaValidationError("سرآیند زیرجدول جدول xref در PDF معتبر نیست.")
            first_object, entry_count = (int(value) for value in subsection.groups())
            if entry_count < 1 or entry_count > 100_000 or first_object + entry_count > 2**31:
                raise MediaValidationError("تعداد یا بازه مدخل‌های جدول xref در PDF معتبر نیست.")
            highest_object_number = max(highest_object_number, first_object + entry_count - 1)
            for index in range(entry_count):
                entry_line, cursor = read_line(cursor, limit)
                entry = re.fullmatch(rb"(\d{10})[ \t](\d{5})[ \t]([nf])[ \t]*", entry_line)
                if entry is None:
                    raise MediaValidationError("یکی از مدخل‌های ثابت‌عرض جدول xref در PDF خراب است.")
                object_offset = int(entry.group(1))
                generation = int(entry.group(2))
                state = entry.group(3)
                object_number = first_object + index
                if generation > 65535 or object_number in section_entries:
                    raise MediaValidationError("نسل یا شماره مدخل جدول xref در PDF معتبر نیست.")
                section_entries[object_number] = (generation, state)
                if state == b"n":
                    if object_offset >= len(payload):
                        raise MediaValidationError("نشانی شیء فعال جدول xref خارج از محدوده فایل است.")
                    header = re.match(rb"(\d+)[ \t]+(\d+)[ \t]+obj\b", payload[object_offset:object_offset + 64])
                    if (
                        header is None
                        or int(header.group(1)) != object_number
                        or int(header.group(2)) != generation
                    ):
                        raise MediaValidationError(
                            "نشانی مدخل فعال باید دقیقاً ابتدای سرآیند شیء و مطابق شماره شیء یا نسل اعلام‌شده باشد."
                        )

        if not saw_trailer:
            raise MediaValidationError("جدول xref فاقد بخش trailer معتبر است.")
        trailer_window = payload[cursor:min(limit, cursor + 4096)]
        dictionary_start = trailer_window.find(b"<<")
        dictionary_end = trailer_window.find(b">>", dictionary_start + 2) if dictionary_start >= 0 else -1
        if dictionary_start < 0 or dictionary_end < 0:
            raise MediaValidationError("دیکشنری trailer جدول xref در PDF ناقص است.")
        trailer = trailer_window[dictionary_start:dictionary_end + 2]
        if re.search(rb"/XRefStm\\b", trailer):
            raise MediaValidationError("PDF hybrid-reference با /XRefStm پشتیبانی نمی‌شود.")
        size_match = re.search(rb"/Size[ \t\r\n]+(\d+)\b", trailer)
        root_match = re.search(rb"/Root[ \t\r\n]+(\d+)[ \t\r\n]+(\d+)[ \t\r\n]+R\b", trailer)
        prev_match = re.search(rb"/Prev[ \t\r\n]+(\d+)\b", trailer)
        if re.search(rb"/Prev\b", trailer) and prev_match is None:
            raise MediaValidationError("مقدار /Prev در trailer جدول xref معتبر نیست.")
        if root_match is None:
            raise MediaValidationError("مقدار /Root در trailer جدول xref وجود ندارد یا معتبر نیست.")
        if (
            size_match is None
            or int(size_match.group(1)) <= highest_object_number
            or int(size_match.group(1)) > 2**31
        ):
            raise MediaValidationError("مقدار /Size در trailer جدول xref معتبر نیست.")
        if latest_root is None and root_match is not None:
            latest_root = tuple(int(value) for value in root_match.groups())
        for number, entry in section_entries.items():
            if number not in first_entries:
                first_entries[number] = entry

        if prev_match is None:
            break
        previous_offset = int(prev_match.group(1))
        if previous_offset >= current_offset or previous_offset in visited:
            raise MediaValidationError("نشانی /Prev باید به بخش قبلیِ عقب‌تر و بدون چرخه اشاره کند.")
        current_offset = previous_offset

    if latest_root is None:
        raise MediaValidationError("هیچ ارجاع /Root معتبری در زنجیره trailerهای PDF پیدا نشد.")
    root_number, root_generation = latest_root
    root_entry = first_entries.get(root_number)
    if root_entry is None or root_entry != (root_generation, b"n"):
        raise MediaValidationError("شیء /Root در زنجیره xref به‌عنوان شیء فعال با نسل صحیح ثبت نشده است.")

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
