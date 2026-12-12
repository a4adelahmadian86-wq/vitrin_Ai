import pytest

from vitrin_ai.media import detect_media_mime


@pytest.mark.parametrize(
    ("filename", "payload", "expected"),
    [
        ("photo.jpg", b"\xff\xd8\xff" + b"jpeg payload", "image/jpeg"),
        ("photo.jpeg", b"\xff\xd8\xff" + b"jpeg payload", "image/jpeg"),
        ("photo.png", b"\x89PNG\r\n\x1a\n" + b"png payload", "image/png"),
        ("photo.webp", b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"payload", "image/webp"),
        ("photo.gif", b"GIF89a" + b"gif payload", "image/gif"),
        ("clip.mp4", b"\x00\x00\x00\x18ftypisom" + b"mp4 payload", "video/mp4"),
        ("file.pdf", b"%PDF-1.7\n" + b"pdf payload", "application/pdf"),
    ],
)
def test_detect_media_mime_accepts_matching_file_signatures(filename, payload, expected):
    assert detect_media_mime(filename, payload) == expected


@pytest.mark.parametrize(
    ("filename", "payload"),
    [
        ("photo.png", b"not a PNG"),
        ("photo.jpg", b"%PDF-1.7\nnot a JPEG"),
        ("photo.exe", b"\x89PNG\r\n\x1a\n"),
        ("clip.mp4", b"not an MP4 container"),
        ("file.pdf", b"GIF89a"),
    ],
)
def test_detect_media_mime_rejects_mismatched_or_unsupported_files(filename, payload):
    assert detect_media_mime(filename, payload) is None



def test_validate_media_payload_rejects_corrupt_image_with_matching_header():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    with pytest.raises(MediaValidationError, match="رمزگشایی نشد"):
        validate_media_payload("broken.png", b"\x89PNG\r\n\x1a\n" + b"not a real PNG")


def test_validate_media_payload_decodes_valid_png_and_checks_expected_mime():
    import io
    from PIL import Image
    from vitrin_ai.media import validate_media_payload

    stream = io.BytesIO()
    Image.new("RGB", (4, 3), (20, 40, 60)).save(stream, format="PNG")
    assert validate_media_payload("good.png", stream.getvalue(), expected_mime="image/png") == "image/png"


def test_validate_media_payload_enforces_pixel_budget():
    import io
    from PIL import Image
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    stream = io.BytesIO()
    Image.new("RGB", (3500, 3500), "white").save(stream, format="PNG")
    with pytest.raises(MediaValidationError, match="۱۲ مگاپیکسل"):
        validate_media_payload("oversized.png", stream.getvalue())



def _mp4_box(box_type, body, *, extended=False):
    if extended:
        size = 16 + len(body)
        return (1).to_bytes(4, "big") + box_type + size.to_bytes(8, "big") + body
    size = 8 + len(body)
    return size.to_bytes(4, "big") + box_type + body


def _valid_mp4():
    ftyp = _mp4_box(b"ftyp", b"isom" + b"\\x00\\x00\\x00\\x00" + b"isom")
    moov = _mp4_box(b"moov", b"mvhd\\x00\\x00\\x00\\x00", extended=True)
    mdat = _mp4_box(b"mdat", b"sample-frame-data")
    return ftyp + moov + mdat


def test_validate_media_payload_accepts_structurally_complete_mp4():
    from vitrin_ai.media import validate_media_payload

    assert validate_media_payload("clip.mp4", _valid_mp4(), expected_mime="video/mp4") == "video/mp4"


@pytest.mark.parametrize(
    "payload",
    [
        _mp4_box(b"ftyp", b"isom\\x00\\x00\\x00\\x00isom") + _mp4_box(b"mdat", b"data"),
        _valid_mp4()[:-4],
        b"\\x00\\x00\\x00\\x64ftypisom",
    ],
)
def test_validate_media_payload_rejects_incomplete_mp4_container(payload):
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    with pytest.raises(MediaValidationError):
        validate_media_payload("broken.mp4", payload)


def test_validate_media_payload_checks_pdf_terminal_structure():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref\n0 2\n"
        + b"0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
    )
    trailer = (
        b"trailer\n<< /Size 2 /Root 1 0 R >>\nstartxref\n"
        + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    valid_pdf = header + catalog + xref + trailer
    assert validate_media_payload("document.pdf", valid_pdf) == "application/pdf"
    with pytest.raises(MediaValidationError, match="نشانگرهای پایانی PDF"):
        validate_media_payload("truncated.pdf", b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n")


def test_validate_media_payload_rejects_pdf_startxref_outside_file_or_not_numeric():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    xref = b"xref\n0 1\n0000000000 65535 f \n"
    for suffix in (
        b"startxref\nnot-a-number\n%%EOF\n",
        b"startxref\n999999\n%%EOF\n",
    ):
        with pytest.raises(MediaValidationError):
            validate_media_payload("bad-xref.pdf", header + xref + suffix)




@pytest.mark.parametrize(
    "xref_body",
    [
        b"xref\nnot-a-subsection\ntrailer\n<< /Size 2 /Root 1 0 R >>\n",
        b"xref\n0 2\n0000000000 65535 f \nbroken-entry\ntrailer\n<< /Size 2 /Root 1 0 R >>\n",
        b"xref\n0 2\n0000000000 65535 f \n9999999999 00000 n \ntrailer\n<< /Size 2 /Root 1 0 R >>\n",
        b"xref\n0 2\n0000000000 65535 f \n0000000009 00000 n \ntrailer\n<< /Size 1 /Root 1 0 R >>\n",
    ],
)
def test_validate_media_payload_rejects_malformed_pdf_xref_tables(xref_body):
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    payload = (
        header + catalog + xref_body
        + b"startxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError):
        validate_media_payload("malformed-xref.pdf", payload)

@pytest.mark.parametrize("eol", [b"\n", b"\r", b"\r\n"])
def test_validate_media_payload_accepts_pdf_xref_line_endings(eol):
    from vitrin_ai.media import validate_media_payload

    header = b"%PDF-1.7" + eol
    catalog = b"1 0 obj" + eol + b"<< /Type /Catalog >>" + eol + b"endobj" + eol
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref" + eol + b"0 2" + eol
        + b"0000000000 65535 f " + eol
        + f"{len(header):010d}".encode("ascii") + b" 00000 n " + eol
    )
    trailer = (
        b"trailer" + eol + b"<< /Size 2 /Root 1 0 R >>" + eol
        + b"startxref" + eol + str(xref_offset).encode("ascii")
        + eol + b"%%EOF" + eol
    )
    assert validate_media_payload("line-endings.pdf", header + catalog + xref + trailer) == "application/pdf"


def test_validate_media_payload_accepts_incremental_pdf_with_inherited_root_entry():
    from vitrin_ai.media import validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    first_xref_offset = len(header) + len(catalog)
    first_xref = (
        b"xref\n0 2\n"
        + b"0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
    )
    first_trailer = (
        b"trailer\n<< /Size 2 /Root 1 0 R >>\nstartxref\n"
        + str(first_xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    prior_revision = header + catalog + first_xref + first_trailer

    info_offset = len(prior_revision)
    info_object = b"2 0 obj\n<< /Producer (Vitrin test) >>\nendobj\n"
    second_xref_offset = info_offset + len(info_object)
    second_xref = (
        b"xref\n2 1\n"
        + f"{info_offset:010d}".encode("ascii") + b" 00000 n \n"
    )
    second_trailer = (
        b"trailer\n<< /Size 3 /Root 1 0 R /Prev "
        + str(first_xref_offset).encode("ascii")
        + b" >>\nstartxref\n"
        + str(second_xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    updated_pdf = prior_revision + info_object + second_xref + second_trailer
    assert validate_media_payload("incremental.pdf", updated_pdf) == "application/pdf"


def test_validate_media_payload_rejects_invalid_incremental_pdf_prev_pointer():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref\n0 2\n"
        + b"0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
    )
    trailer = (
        b"trailer\n<< /Size 2 /Root 1 0 R /Prev 999999 >>\n"
        + b"startxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="/Prev"):
        validate_media_payload("bad-prev.pdf", header + catalog + xref + trailer)


def test_validate_media_payload_rejects_pdf_xref_offset_for_different_object_number():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    object_one = b"1 0 obj\n<< /Type /Pages >>\nendobj\n"
    object_two_offset = len(header) + len(object_one)
    object_two = b"2 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(object_one) + len(object_two)
    xref = (
        b"xref\n0 3\n"
        + b"0000000000 65535 f \n"
        + f"{object_two_offset:010d}".encode("ascii") + b" 00000 n \n"
        + f"{object_two_offset:010d}".encode("ascii") + b" 00000 n \n"
    )
    trailer = (
        b"trailer\n<< /Size 3 /Root 1 0 R >>\nstartxref\n"
        + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="شیء یا نسل"):
        validate_media_payload("wrong-object-offset.pdf", header + object_one + object_two + xref + trailer)


def test_validate_media_payload_rejects_pdf_trailer_root_not_present_as_active_xref_entry():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref\n0 2\n"
        + b"0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
    )
    trailer = (
        b"trailer\n<< /Size 2 /Root 0 65535 R >>\nstartxref\n"
        + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="/Root"):
        validate_media_payload("bad-root.pdf", header + catalog + xref + trailer)


def test_validate_media_payload_rejects_pdf_startxref_pointing_to_non_xref_object():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    payload = (
        header + catalog
        + b"startxref\n" + str(len(header)).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="جدول xref"):
        validate_media_payload("wrong-target.pdf", payload)


def test_validate_media_payload_rejects_unvalidated_pdf_xref_stream_target():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    xref_stream = (
        b"1 0 obj\n<< /Type /XRef /Size 1 /W [1 2 1] >>\n"
        b"stream\n\x00\x00\xff\nendstream\nendobj\n"
    )
    payload = (
        header + xref_stream
        + b"startxref\n" + str(len(header)).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="xref-stream"):
        validate_media_payload("xref-stream.pdf", payload)

def test_validate_media_payload_rejects_fragmented_mp4_without_initial_movie_metadata():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    ftyp = _mp4_box(b"ftyp", b"isom\\x00\\x00\\x00\\x00isom")
    moof = _mp4_box(b"moof", b"mfhd\\x00\\x00\\x00\\x00")
    mdat = _mp4_box(b"mdat", b"fragment-data")

    with pytest.raises(MediaValidationError, match="moov"):
        validate_media_payload("fragment-without-init.mp4", ftyp + moof + mdat)


def test_validate_media_payload_accepts_fragmented_mp4_with_movie_metadata():
    from vitrin_ai.media import validate_media_payload

    ftyp = _mp4_box(b"ftyp", b"isom\\x00\\x00\\x00\\x00isom")
    moov = _mp4_box(b"moov", b"mvhd\\x00\\x00\\x00\\x00")
    moof = _mp4_box(b"moof", b"mfhd\\x00\\x00\\x00\\x00")
    mdat = _mp4_box(b"mdat", b"fragment-data")

    assert validate_media_payload(
        "fragmented.mp4", ftyp + moov + moof + mdat, expected_mime="video/mp4"
    ) == "video/mp4"


def test_pdf_xref_rejects_prev_pointer_to_malformed_prior_table():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    malformed_prior = b"xref\nnot-a-subsection\ntrailer\n<< /Size 2 /Root 1 0 R >>\n"
    prior_offset = len(header)
    catalog_offset = prior_offset + len(malformed_prior)
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    current_xref_offset = catalog_offset + len(catalog)
    current_xref = (
        b"xref\n0 1\n0000000000 65535 f \n"
        b"trailer\n<< /Size 2 /Root 1 0 R /Prev "
        + str(prior_offset).encode("ascii") + b" >>\n"
    )
    payload = (
        header + malformed_prior + catalog + current_xref
        + b"startxref\n" + str(current_xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError):
        validate_media_payload("malformed-prev-chain.pdf", payload)


def test_pdf_xref_rejects_offset_one_byte_before_object_header():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref\n0 2\n0000000000 65535 f \n"
        + f"{len(header)-1:010d}".encode("ascii") + b" 00000 n \n"
    )
    payload = (
        header + catalog + xref + b"trailer\n<< /Size 2 /Root 1 0 R >>\n"
        + b"startxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="دقیقاً ابتدای"):
        validate_media_payload("misaligned-object-offset.pdf", payload)


def test_pdf_xref_rejects_generation_above_pdf_limit():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 65536 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref\n0 2\n0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 65536 n \n"
    )
    payload = (
        header + catalog + xref + b"trailer\n<< /Size 2 /Root 1 65536 R >>\n"
        + b"startxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError):
        validate_media_payload("bad-generation.pdf", payload)


def test_pdf_xref_rejects_malformed_root_reference_even_when_previous_revision_has_root():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    old_xref_offset = len(header) + len(catalog)
    old_xref = (
        b"xref\n0 2\n0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
        + b"trailer\n<< /Size 2 /Root 1 0 R >>\n"
    )
    old_revision = header + catalog + old_xref
    extra = b"2 0 obj\n<< /Producer (test) >>\nendobj\n"
    new_xref_offset = len(old_revision) + len(extra)
    new_xref = (
        b"xref\n2 1\n"
        + f"{len(old_revision):010d}".encode("ascii") + b" 00000 n \n"
        + b"trailer\n<< /Size 3 /Root malformed /Prev "
        + str(old_xref_offset).encode("ascii") + b" >>\n"
    )
    payload = (
        old_revision + extra + new_xref
        + b"startxref\n" + str(new_xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="/Root"):
        validate_media_payload("malformed-root.pdf", payload)


def test_pdf_xref_rejects_missing_root_in_latest_incremental_trailer():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    old_xref_offset = len(header) + len(catalog)
    old_xref = (
        b"xref\n0 2\n0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
        + b"trailer\n<< /Size 2 /Root 1 0 R >>\n"
    )
    old_revision = header + catalog + old_xref
    info = b"2 0 obj\n<< /Producer (test) >>\nendobj\n"
    new_xref_offset = len(old_revision) + len(info)
    new_xref = (
        b"xref\n2 1\n"
        + f"{len(old_revision):010d}".encode("ascii") + b" 00000 n \n"
        + b"trailer\n<< /Size 3 /Prev "
        + str(old_xref_offset).encode("ascii") + b" >>\n"
    )
    payload = (
        old_revision + info + new_xref
        + b"startxref\n" + str(new_xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="/Root"):
        validate_media_payload("missing-latest-root.pdf", payload)


def test_pdf_xref_rejects_prev_cycle_to_current_section():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref\n0 2\n0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
        + b"trailer\n<< /Size 2 /Root 1 0 R /Prev "
        + str(xref_offset).encode("ascii") + b" >>\n"
    )
    payload = (
        header + catalog + xref
        + b"startxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="/Prev"):
        validate_media_payload("cyclic-prev.pdf", payload)



def test_pdf_xref_rejects_hybrid_xref_stream_reference_with_escaped_name():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref\n0 2\n0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
        + b"trailer\n<< /Size 2 /Root 1 0 R /XRef#53tm 123 >>\n"
    )
    payload = (
        header + catalog + xref
        + b"startxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="XRefStm"):
        validate_media_payload("escaped-hybrid-xref.pdf", payload)


def test_pdf_trailer_parser_accepts_escaped_structural_name_keys():
    from vitrin_ai.media import validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref\n0 2\n0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
        + b"trailer\n<< /Siz#65 2 /R#6fot 1 0 R >>\n"
    )
    payload = (
        header + catalog + xref
        + b"startxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    assert validate_media_payload("escaped-keys.pdf", payload) == "application/pdf"


def test_pdf_trailer_parser_rejects_malformed_name_escape():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref\n0 2\n0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
        + b"trailer\n<< /Size 2 /Root 1 0 R /XRef#5 123 >>\n"
    )
    payload = (
        header + catalog + xref
        + b"startxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="escape"):
        validate_media_payload("malformed-name-escape.pdf", payload)


def test_pdf_xref_rejects_unsupported_hybrid_xref_stream_reference():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref\n0 2\n0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
        + b"trailer\n<< /Size 2 /Root 1 0 R /XRefStm 123 >>\n"
    )
    payload = (
        header + catalog + xref
        + b"startxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="XRefStm"):
        validate_media_payload("hybrid-xref.pdf", payload)


@pytest.mark.parametrize(
    "trailer_extra",
    [
        b"/Info (/Root 1 0 R)",
        b"/Info <2F526F6F74203120302052>",
        b"/Info [/Root 1 0 R]",
        b"/Info << /Root 1 0 R >>",
        b"% /Root 1 0 R\n",
        b"/Root 1 0 R /Root 1 0 R",
        b"/Root 1 0 R /R#6fot 1 0 R",
    ],
)
def test_pdf_xref_does_not_accept_root_tokens_inside_comments_strings_or_duplicates(trailer_extra):
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref\n0 2\n0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
        + b"trailer\n<< /Size 2 "
        + trailer_extra
        + b" >>\n"
    )
    payload = (
        header + catalog + xref
        + b"startxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="/Root|کلید ساختاری تکراری"):
        validate_media_payload("fake-root-token.pdf", payload)


def test_pdf_xref_trailer_parser_accepts_id_array_and_other_indirect_references():
    from vitrin_ai.media import validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_offset = len(header) + len(catalog)
    xref = (
        b"xref\n0 2\n0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
        + b"trailer\n<< /Size 2 /Root 1 0 R /Info 1 0 R /ID [<ABCD> <EF01>] >>\n"
    )
    payload = (
        header + catalog + xref
        + b"startxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    assert validate_media_payload("trailer-id-array.pdf", payload) == "application/pdf"


def test_pdf_xref_rejects_latest_size_smaller_than_previous_revision_size():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    info = b"2 0 obj\n<< /Producer (test) >>\nendobj\n"
    old_xref_offset = len(header) + len(catalog) + len(info)
    old_xref = (
        b"xref\n0 3\n0000000000 65535 f \n"
        + f"{len(header):010d}".encode("ascii") + b" 00000 n \n"
        + f"{len(header) + len(catalog):010d}".encode("ascii") + b" 00000 n \n"
        + b"trailer\n<< /Size 3 /Root 1 0 R >>\n"
    )
    old_revision = header + catalog + info + old_xref
    extra = b"3 0 obj\n<< /Producer (new) >>\nendobj\n"
    new_xref_offset = len(old_revision) + len(extra)
    new_xref = (
        b"xref\n0 1\n0000000000 65535 f \n"
        + b"trailer\n<< /Size 2 /Root 1 0 R /Prev "
        + str(old_xref_offset).encode("ascii") + b" >>\n"
    )
    payload = (
        old_revision + extra + new_xref
        + b"startxref\n" + str(new_xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="/Size"):
        validate_media_payload("shrinking-size.pdf", payload)


def test_pdf_xref_rejects_active_object_offset_after_its_xref_table():
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    header = b"%PDF-1.7\n"
    xref_offset = len(header)
    catalog = b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    xref_template = (
        b"xref\n0 2\n0000000000 65535 f \n"
        + b"0000000000 00000 n \n"
        + b"trailer\n<< /Size 2 /Root 1 0 R >>\n"
    )
    object_offset = xref_offset + len(xref_template)
    xref = xref_template.replace(
        b"0000000000 00000 n",
        f"{object_offset:010d}".encode("ascii") + b" 00000 n",
        1,
    )
    payload = (
        header + xref + catalog
        + b"startxref\n" + str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    )
    with pytest.raises(MediaValidationError, match="پیش از جدول xref"):
        validate_media_payload("object-after-xref.pdf", payload)
