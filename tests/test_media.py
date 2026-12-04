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
