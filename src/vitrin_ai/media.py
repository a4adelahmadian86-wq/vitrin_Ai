"""Bounded media signature, container and still-image decoding checks.

Image files are decoded within explicit pixel/frame budgets before storage or upload.
MP4 receives bounded top-level ISO-BMFF box checks. PDF receives bounded classic-xref
revision-chain checks; xref streams and hybrid references are rejected until fully parsed.
These checks are not a full PDF parser, full media decoder or malware scanner.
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


def _parse_pdf_trailer_dictionary(data: bytes) -> list[tuple[bytes, tuple[str, object]]]:
    """Parse a bounded PDF dictionary, ignoring names inside strings, comments and nested values."""
    whitespace = b"\x00\x09\x0a\x0c\x0d\x20"
    delimiters = b"()<>[]{}/%"
    budget = [0]

    def skip_space_comments(position: int) -> int:
        while position < len(data):
            byte = data[position:position + 1]
            if byte in (b"\x00", b"\x09", b"\x0a", b"\x0c", b"\x0d", b"\x20"):
                position += 1
                continue
            if byte == b"%":
                while position < len(data) and data[position:position + 1] not in (b"\r", b"\n"):
                    position += 1
                continue
            break
        return position

    def read_name(position: int) -> tuple[bytes, int]:
        if data[position:position + 1] != b"/":
            raise MediaValidationError("کلید دیکشنری trailer در PDF نامعتبر است.")
        end = position + 1
        while end < len(data):
            byte = data[end:end + 1]
            if byte in whitespace or byte in delimiters:
                break
            end += 1
        if end == position + 1:
            raise MediaValidationError("نام خالی در دیکشنری trailer PDF مجاز نیست.")
        raw_name = data[position + 1:end]
        decoded = bytearray()
        index = 0
        while index < len(raw_name):
            if raw_name[index:index + 1] == b"#":
                escaped = raw_name[index + 1:index + 3]
                if len(escaped) != 2 or re.fullmatch(rb"[0-9A-Fa-f]{2}", escaped) is None:
                    raise MediaValidationError("کدگذاری escape نام در دیکشنری trailer PDF نامعتبر است.")
                decoded.append(int(escaped, 16))
                index += 3
            else:
                decoded.append(raw_name[index])
                index += 1
        return bytes(decoded), end

    def read_regular(position: int) -> tuple[bytes, int]:
        end = position
        while end < len(data):
            byte = data[end:end + 1]
            if byte in whitespace or byte in delimiters:
                break
            end += 1
        if end == position:
            raise MediaValidationError("توکن نامعتبر در دیکشنری trailer PDF دیده شد.")
        return data[position:end], end

    def parse_object(position: int, depth: int = 0) -> tuple[tuple[str, object], int]:
        budget[0] += 1
        if budget[0] > 2048 or depth > 24:
            raise MediaValidationError("دیکشنری trailer PDF بیش از حد پیچیده است.")
        position = skip_space_comments(position)
        if position >= len(data):
            raise MediaValidationError("مقدار دیکشنری trailer PDF ناقص است.")

        if data.startswith(b"<<", position):
            position += 2
            entries: list[tuple[bytes, tuple[str, object]]] = []
            while True:
                position = skip_space_comments(position)
                if data.startswith(b">>", position):
                    return ("dictionary", entries), position + 2
                if position >= len(data) or data[position:position + 1] != b"/":
                    raise MediaValidationError("ساختار دیکشنری تو در تو در trailer PDF نامعتبر است.")
                key, position = read_name(position)
                value, position = parse_object(position, depth + 1)
                entries.append((key, value))

        if data[position:position + 1] == b"[":
            position += 1
            while True:
                position = skip_space_comments(position)
                if position >= len(data):
                    raise MediaValidationError("آرایه در دیکشنری trailer PDF بسته نشده است.")
                if data[position:position + 1] == b"]":
                    return ("array", None), position + 1
                _value, position = parse_object(position, depth + 1)

        if data[position:position + 1] == b"(":
            position += 1
            nesting = 1
            while position < len(data) and nesting:
                byte = data[position:position + 1]
                if byte == b"\\":
                    position += 2
                    continue
                if byte == b"(":
                    nesting += 1
                elif byte == b")":
                    nesting -= 1
                position += 1
            if nesting:
                raise MediaValidationError("رشتهٔ literal در دیکشنری trailer PDF بسته نشده است.")
            return ("string", None), position

        if data[position:position + 1] == b"<" and not data.startswith(b"<<", position):
            end = data.find(b">", position + 1)
            if end < 0:
                raise MediaValidationError("رشتهٔ hexadecimal در دیکشنری trailer PDF بسته نشده است.")
            return ("hex-string", None), end + 1

        if data[position:position + 1] == b"/":
            name, end = read_name(position)
            return ("name", name), end

        token, end = read_regular(position)
        if re.fullmatch(rb"[0-9]+", token):
            number = int(token)
            probe = skip_space_comments(end)
            if probe < len(data) and data[probe:probe + 1] in b"0123456789":
                second, second_end = read_regular(probe)
                if re.fullmatch(rb"[0-9]+", second):
                    probe_two = skip_space_comments(second_end)
                    if data.startswith(b"R", probe_two):
                        after_reference = probe_two + 1
                        if (
                            after_reference == len(data)
                            or data[after_reference:after_reference + 1] in whitespace
                            or data[after_reference:after_reference + 1] in delimiters
                        ):
                            return ("reference", (number, int(second))), after_reference
            return ("integer", number), end
        if token in (b"true", b"false", b"null"):
            return ("keyword", token), end
        return ("keyword", token), end

    position = skip_space_comments(0)
    value, end = parse_object(position)
    if value[0] != "dictionary":
        raise MediaValidationError("trailer در PDF باید با یک دیکشنری آغاز شود.")
    return value[1]


def _validate_pdf_xref_table(payload: bytes, xref_offset: int) -> None:
    """Parse classic xref tables and a bounded, cycle-free /Prev chain."""
    max_section_bytes = 2_097_152
    max_sections = 32
    visited: set[int] = set()
    first_entries: dict[int, tuple[int, bytes]] = {}
    latest_root: tuple[int, int] | None = None
    latest_size: int | None = None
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
                    if object_offset >= current_offset:
                        raise MediaValidationError(
                            "نشانی شیء فعال باید پیش از جدول xref همان revision قرار داشته باشد."
                        )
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
        trailer_entries = _parse_pdf_trailer_dictionary(trailer_window)
        structural: dict[bytes, tuple[str, object]] = {}
        for key, value in trailer_entries:
            if key in (b"Size", b"Root", b"Prev", b"XRefStm"):
                if key in structural:
                    raise MediaValidationError("کلید ساختاری تکراری در trailer جدول xref PDF وجود دارد.")
                structural[key] = value

        size_value = structural.get(b"Size")
        root_value = structural.get(b"Root")
        prev_value = structural.get(b"Prev")
        if b"XRefStm" in structural:
            raise MediaValidationError("PDF hybrid-reference با /XRefStm پشتیبانی نمی‌شود.")
        if size_value is None or size_value[0] != "integer":
            raise MediaValidationError("مقدار /Size در trailer جدول xref معتبر نیست.")
        size = int(size_value[1])
        if size <= highest_object_number or size > 2**31:
            raise MediaValidationError("مقدار /Size در trailer جدول xref معتبر نیست.")
        if latest_size is None:
            latest_size = size
        elif size > latest_size:
            raise MediaValidationError("مقدار /Size در revision قبلی از /Size نسخه جدیدتر بیشتر است.")
        if root_value is None or root_value[0] != "reference":
            raise MediaValidationError("مقدار /Root در trailer جدول xref وجود ندارد یا معتبر نیست.")
        root_match_value = root_value[1]
        if latest_root is None:
            latest_root = (int(root_match_value[0]), int(root_match_value[1]))
        if prev_value is not None and prev_value[0] != "integer":
            raise MediaValidationError("مقدار /Prev در trailer جدول xref معتبر نیست.")
        for number, entry in section_entries.items():
            if number not in first_entries:
                first_entries[number] = entry

        if prev_value is None:
            break
        previous_offset = int(prev_value[1])
        if previous_offset >= current_offset or previous_offset in visited:
            raise MediaValidationError("نشانی /Prev باید به بخش قبلیِ عقب‌تر و بدون چرخه اشاره کند.")
        current_offset = previous_offset

    if latest_root is None:
        raise MediaValidationError("هیچ ارجاع /Root معتبری در زنجیره trailerهای PDF پیدا نشد.")
    root_number, root_generation = latest_root
    if latest_size is None or root_number >= latest_size:
        raise MediaValidationError("شماره شیء /Root خارج از محدوده /Size نسخه نهایی PDF است.")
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
