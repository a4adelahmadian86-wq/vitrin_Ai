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
        validate_media_payload("broken.png", b"\\x89PNG\\r\\n\\x1a\\n" + b"not a real PNG")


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



def test_validate_media_payload_rejects_excessive_animation_frames():
    import io
    from PIL import Image
    from vitrin_ai.media import MediaValidationError, validate_media_payload

    frames = [Image.new("RGB", (2, 2), (index, index, index)) for index in range(121)]
    stream = io.BytesIO()
    frames[0].save(
        stream, format="GIF", save_all=True, append_images=frames[1:],
        duration=20, loop=0, optimize=False,
    )
    with pytest.raises(MediaValidationError, match="۱۲۰ فریم"):
        validate_media_payload("too-many.gif", stream.getvalue())
