from __future__ import annotations

import io
import json
import urllib.error

import pytest
from PIL import Image

from vitrin_ai.eitaayar import EitaaYarClient, EitaaYarError, EitaaYarPreflightError, _safe_upload_filename


def _image_bytes(image_format, color=(20, 40, 60)):
    stream = io.BytesIO()
    Image.new("RGB", (4, 3), color).save(stream, format=image_format)
    return stream.getvalue()


def _png_bytes(color=(20, 40, 60)):
    return _image_bytes("PNG", color)


def _mp4_box(box_type, body):
    return (8 + len(body)).to_bytes(4, "big") + box_type + body


def _mp4_bytes():
    return (
        _mp4_box(b"ftyp", b"isom\\x00\\x00\\x00\\x00isom")
        + _mp4_box(b"moov", b"mvhd\\x00\\x00\\x00\\x00")
        + _mp4_box(b"mdat", b"sample-frame-data")
    )


def _pdf_bytes():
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
    return header + catalog + xref + trailer


class FakeResponse:
    def __init__(self, data, url):
        self.data = data
        self.url = url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.data[:size]

    def geturl(self):
        return self.url


class FakeOpener:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.request = response, error, None
        self.calls = 0

    def open(self, request, timeout):
        self.calls += 1
        self.request = request
        if self.error:
            raise self.error
        return self.response


class SequenceOpener:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append(request)
        if not self.responses:
            raise AssertionError("unexpected extra API request")
        response_value = self.responses.pop(0)
        if isinstance(response_value, Exception):
            raise response_value
        return response_value


def response(payload, method, token="bot123456:abcdefghijklmnop"):
    url = f"https://eitaayar.ir/api/{token}/{method}"
    return FakeResponse(json.dumps(payload).encode(), url)


def test_token_and_chat_id_validation():
    with pytest.raises(EitaaYarError):
        EitaaYarClient("bad")
    with pytest.raises(EitaaYarError):
        EitaaYarClient.validate_chat_id("@bad channel")
    assert EitaaYarClient.validate_chat_id("@my_channel") == "my_channel"
    assert EitaaYarClient.validate_chat_id("my_channel") == "my_channel"
    for invalid in (" my_channel", "my_channel ", "\tmy_channel", "@my_channel "):
        with pytest.raises(EitaaYarError):
            EitaaYarClient.validate_chat_id(invalid)
    with pytest.raises(EitaaYarError, match="شناسه عددی"):
        EitaaYarClient.validate_chat_id("123456789")


def test_public_send_methods_fail_closed_when_get_chat_is_unsupported(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener(response({"ok": False, "description": "method not found"}, "getChat"))
    client = EitaaYarClient(token, opener=opener)
    with pytest.raises(EitaaYarPreflightError, match="getChat"):
        client.send_message("my_channel", "نباید ارسال شود")
    source = tmp_path / "cover.png"
    source.write_bytes(_png_bytes())
    opener = FakeOpener(response({"ok": False, "description": "method not found"}, "getChat"))
    client = EitaaYarClient(token, opener=opener)
    with pytest.raises(EitaaYarPreflightError, match="getChat"):
        client.send_file("my_channel", source)
    assert opener.request is not None
    assert opener.request.full_url.endswith("/getChat")
    assert opener.calls == 1


def test_get_me_uses_documented_endpoint_and_parses_bot():
    opener = FakeOpener(response({"ok": True, "result": {
        "id": 42, "username": "vitrin_bot", "first_name": "Vitrin"
    }}, "getMe"))
    client = EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)
    bot = client.get_me()
    assert bot.bot_id == 42
    assert bot.username == "vitrin_bot"
    assert opener.request.full_url.endswith("/getMe")
    assert opener.request.get_method() == "POST"


def test_get_chat_is_a_no_send_public_channel_preflight():
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener(response({"ok": True, "result": {
        "id": -100, "username": "my_channel", "type": "channel"
    }}, "getChat"))
    client = EitaaYarClient(token, opener=opener)
    chat = client.get_chat("@my_channel")
    assert chat.chat_id == -100
    assert chat.username == "my_channel"
    assert chat.chat_type == "public"
    assert opener.request.full_url.endswith("/getChat")
    assert b"chat_id=my_channel" in opener.request.data


@pytest.mark.parametrize(
    "result",
    [
        {"id": 123, "username": "my_channel", "type": "private"},
        {"id": -10, "username": "other_channel", "type": "channel"},
        {"id": -10, "type": "channel"},
        {"id": -10, "username": "my_channel", "type": "group"},
    ],
)
def test_get_chat_rejects_non_public_or_mismatched_destination(result):
    opener = FakeOpener(response({"ok": True, "result": result}, "getChat"))
    with pytest.raises(EitaaYarPreflightError, match="کانال عمومی"):
        EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener).get_chat("my_channel")
    assert opener.request.full_url.endswith("/getChat")


def test_public_send_performs_get_chat_before_send_message():
    token = "bot123456:abcdefghijklmnop"
    opener = SequenceOpener([
        response({"ok": True, "result": {"id": -10, "username": "my_channel", "type": "channel"}}, "getChat", token),
        response({"ok": True, "result": {
            "message_id": 88, "chat": {"id": -10, "username": "my_channel", "type": "channel"},
            "text": "سلام کانال"
        }}, "sendMessage", token),
    ])
    sent = EitaaYarClient(token, opener=opener).send_message("my_channel", "سلام کانال")
    assert sent.message_id == 88
    assert sent.chat_type == "public"
    assert [request.full_url.rsplit("/", 1)[-1] for request in opener.requests] == ["getChat", "sendMessage"]


def test_send_message_form_encodes_channel_and_verifies_response():
    opener = FakeOpener(response({"ok": True, "result": {
        "message_id": 88, "chat": {"id": -10, "username": "my_channel", "type": "public"},
        "text": "سلام کانال"
    }}, "sendMessage"))
    client = EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)
    sent = client._send_message_after_public_channel_preflight("@my_channel", "سلام کانال")
    assert sent.message_id == 88
    assert sent.chat_username == "my_channel"
    assert b"chat_id=my_channel" in opener.request.data
    assert b"%D8%B3%D9%84%D8%A7" in opener.request.data


def test_send_message_requires_documented_message_id_after_network_response():
    token = "bot123456:abcdefghijklmnop"
    for result in (
        {"chat": {"id": -10, "username": "my_channel", "type": "public"}, "text": "سلام"},
        {"message_id": None, "chat": {"id": -10, "username": "my_channel", "type": "public"}, "text": "سلام"},
        {"message_id": 0, "chat": {"id": -10, "username": "my_channel", "type": "public"}, "text": "سلام"},
    ):
        opener = FakeOpener(response({"ok": True, "result": result}, "sendMessage"))
        with pytest.raises(EitaaYarError, match="نتیجه انتشار نامشخص"):
            EitaaYarClient(token, opener=opener)._send_message_after_public_channel_preflight("my_channel", "سلام")
        assert opener.request is not None


def test_send_message_rejects_non_success_and_text_mismatch():
    opener = FakeOpener(response({"ok": False, "description": "denied"}, "sendMessage"))
    client = EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)
    with pytest.raises(EitaaYarError):
        client._send_message_after_public_channel_preflight("my_channel", "سلام")
    opener = FakeOpener(response({"ok": True, "result": {
        "message_id": 88, "chat": {"username": "my_channel", "type": "public"}, "text": "متن دیگر"
    }}, "sendMessage"))
    with pytest.raises(EitaaYarError):
        EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)._send_message_after_public_channel_preflight(
            "my_channel", "متن تأییدشده"
        )


def test_timeout_is_not_retried_and_reported_ambiguous():
    opener = FakeOpener(error=TimeoutError())
    client = EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)
    with pytest.raises(EitaaYarError, match="نتیجه عملیات نامشخص"):
        client._send_message_after_public_channel_preflight("my_channel", "متن")
    assert opener.request is not None
    assert opener.calls == 1


def test_http_server_error_after_send_is_reported_ambiguous_without_retry():
    token = "bot123456:abcdefghijklmnop"
    url = f"https://eitaayar.ir/api/{token}/sendMessage"
    opener = FakeOpener(error=urllib.error.HTTPError(url, 503, "service unavailable", {}, io.BytesIO()))
    with pytest.raises(EitaaYarError, match="نتیجه نامشخص.*تکرار نکن"):
        EitaaYarClient(token, opener=opener)._send_message_after_public_channel_preflight("my_channel", "متن")
    assert opener.request is not None
    assert opener.calls == 1


def test_http_client_error_is_reported_as_rejected_not_ambiguous():
    token = "bot123456:abcdefghijklmnop"
    url = f"https://eitaayar.ir/api/{token}/sendMessage"
    opener = FakeOpener(error=urllib.error.HTTPError(url, 400, "bad request", {}, io.BytesIO()))
    with pytest.raises(EitaaYarError, match="درخواست را نپذیرفت"):
        EitaaYarClient(token, opener=opener)._send_message_after_public_channel_preflight("my_channel", "متن")
    assert opener.request is not None


def test_http_server_error_during_file_send_is_reported_ambiguous_without_retry(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    url = f"https://eitaayar.ir/api/{token}/sendFile"
    source = tmp_path / "cover.png"
    source.write_bytes(_png_bytes())
    opener = FakeOpener(error=urllib.error.HTTPError(url, 502, "bad gateway", {}, io.BytesIO()))
    with pytest.raises(EitaaYarError, match="نتیجه نامشخص.*تکرار نکن"):
        EitaaYarClient(token, opener=opener)._send_file_after_public_channel_preflight("my_channel", source)
    assert opener.request is not None
    assert opener.calls == 1


def test_redirect_is_not_followed():
    opener = FakeOpener(error=urllib.error.URLError("redirect refused"))
    client = EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)
    with pytest.raises(EitaaYarError):
        client.get_me()


def test_upload_filename_sanitizer_rejects_header_injection():
    assert _safe_upload_filename('cover"\r\nX-Injected: yes.png') == "attachment.png"
    assert _safe_upload_filename("payload.bad-extension-with-unsafe-chars!") == "attachment.bin"


def test_public_send_file_performs_get_chat_before_upload(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    source = tmp_path / "cover.png"
    source.write_bytes(_png_bytes())
    opener = SequenceOpener([
        response({"ok": True, "result": {"id": -10, "username": "my_channel", "type": "channel"}}, "getChat", token),
        response({"ok": True, "result": {
            "message_id": 91, "chat": {"id": -10, "username": "my_channel", "type": "channel"},
            "caption": "کپشن"
        }}, "sendFile", token),
    ])
    sent = EitaaYarClient(token, opener=opener).send_file("my_channel", source, caption="کپشن")
    assert sent.message_id == 91
    assert sent.chat_type == "public"
    assert [request.full_url.rsplit("/", 1)[-1] for request in opener.requests] == ["getChat", "sendFile"]


def test_send_file_uses_multipart_and_returns_message_identity(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    url = f"https://eitaayar.ir/api/{token}/sendFile"
    opener = FakeOpener(FakeResponse(json.dumps({"ok": True, "result": {
        "message_id": 91, "chat": {"id": -10, "username": "my_channel", "type": "public"}
    }}).encode(), url))
    source = tmp_path / "cover.png"
    source.write_bytes(_png_bytes())
    result = EitaaYarClient(token, opener=opener)._send_file_after_public_channel_preflight(
        "@my_channel", source, caption="کپشن", title="عنوان",
        date=1790000000, disable_notification=True,
    )
    assert result.message_id == 91
    assert opener.request.full_url.endswith("/sendFile")
    assert result.chat_username == "my_channel"
    assert b'name="chat_id"' in opener.request.data
    assert b'name="caption"' in opener.request.data
    assert b'name="title"' in opener.request.data
    assert b'name="date"' in opener.request.data
    assert b'1790000000' in opener.request.data
    assert b'name="disable_notification"' in opener.request.data
    assert b'name="file"; filename="attachment.png"' in opener.request.data
    assert b"\x89PNG\r\n\x1a\n" in opener.request.data
    assert "multipart/form-data" in opener.request.get_header("Content-type")



def test_send_file_rejects_bytes_changed_after_approval_before_network_request(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener()
    source = tmp_path / "cover.png"
    approved_bytes = _png_bytes((1, 2, 3))
    source.write_bytes(_png_bytes((4, 5, 6)))
    import hashlib

    approved_hash = hashlib.sha256(approved_bytes).hexdigest()
    with pytest.raises(EitaaYarPreflightError, match="رسانه تأییدشده"):
        EitaaYarClient(token, opener=opener)._send_file_after_public_channel_preflight(
            "my_channel", source, caption="کپشن", expected_sha256=approved_hash
        )
    assert opener.request is None


def test_send_file_rejects_malformed_expected_hash_before_network_request(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener()
    source = tmp_path / "cover.png"
    source.write_bytes(_png_bytes())
    with pytest.raises(EitaaYarPreflightError, match="هش مرجع رسانه معتبر نیست"):
        EitaaYarClient(token, opener=opener)._send_file_after_public_channel_preflight(
            "my_channel", source, expected_sha256="not-a-sha256"
        )
    assert opener.request is None


def test_send_file_rejects_mislabeled_media_before_network_request(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener()
    source = tmp_path / "not-really.png"
    source.write_bytes(b"this is not a PNG")
    with pytest.raises(EitaaYarError, match="محتوای واقعی"):
        EitaaYarClient(token, opener=opener)._send_file_after_public_channel_preflight("my_channel", source)
    assert opener.request is None


def test_send_file_rejects_invalid_scheduled_timestamp(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    source = tmp_path / "cover.png"
    source.write_bytes(_png_bytes())
    client = EitaaYarClient(token, opener=FakeOpener())
    with pytest.raises(EitaaYarError, match="timestamp مثبت"):
        client._send_file_after_public_channel_preflight("my_channel", source, date=0)


def test_send_file_rejects_long_caption_and_empty_file(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener(FakeResponse(b'{"ok":true,"result":{}}',
                                     f"https://eitaayar.ir/api/{token}/sendFile"))
    client = EitaaYarClient(token, opener=opener)
    source = tmp_path / "cover.png"
    source.write_bytes(b"x")
    with pytest.raises(EitaaYarError, match="۱۰۰۰ نویسه"):
        client._send_file_after_public_channel_preflight("my_channel", source, caption="x" * 1001)
    source.write_bytes(b"")
    with pytest.raises(EitaaYarError, match="۲۰ مگابایت"):
        client._send_file_after_public_channel_preflight("my_channel", source)


def test_send_message_rejects_private_or_mismatched_destination():
    token = "bot123456:abcdefghijklmnop"
    for chat in (
        {"id": 10, "username": "my_channel", "type": "private"},
        {"id": 10, "username": "someone_else", "type": "public"},
        {"id": 10, "username": "my_channel"},
    ):
        opener = FakeOpener(response({
            "ok": True,
            "result": {"message_id": 90, "chat": chat, "text": "سلام"},
        }, "sendMessage"))
        with pytest.raises(EitaaYarError, match="کانال عمومی"):
            EitaaYarClient(token, opener=opener)._send_message_after_public_channel_preflight("my_channel", "سلام")


def test_send_file_requires_documented_message_id_after_network_response(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    url = f"https://eitaayar.ir/api/{token}/sendFile"
    source = tmp_path / "cover.png"
    source.write_bytes(_png_bytes())
    for result in (
        {"chat": {"id": -10, "username": "my_channel", "type": "public"}, "caption": "کپشن"},
        {"message_id": "", "chat": {"id": -10, "username": "my_channel", "type": "public"}, "caption": "کپشن"},
    ):
        opener = FakeOpener(FakeResponse(json.dumps({"ok": True, "result": result}).encode(), url))
        with pytest.raises(EitaaYarError, match="نتیجه انتشار نامشخص"):
            EitaaYarClient(token, opener=opener)._send_file_after_public_channel_preflight("my_channel", source, caption="کپشن")
        assert opener.request is not None


def test_send_file_rejects_private_destination(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    url = f"https://eitaayar.ir/api/{token}/sendFile"
    opener = FakeOpener(FakeResponse(json.dumps({"ok": True, "result": {
        "message_id": 92,
        "chat": {"id": 10, "username": "my_channel", "type": "private"},
    }}).encode(), url))
    source = tmp_path / "cover.png"
    source.write_bytes(_png_bytes())
    with pytest.raises(EitaaYarError, match="کانال عمومی"):
        EitaaYarClient(token, opener=opener)._send_file_after_public_channel_preflight("my_channel", source)


def test_send_file_rejects_mismatched_returned_caption(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener(response({
        "ok": True,
        "result": {
            "message_id": 93,
            "chat": {"id": -10, "username": "my_channel", "type": "public"},
            "caption": "کپشن تغییر یافته",
        },
    }, "sendFile"))
    source = tmp_path / "cover.png"
    source.write_bytes(_png_bytes())

    with pytest.raises(EitaaYarError, match="کپشن بازگشتی"):
        EitaaYarClient(token, opener=opener)._send_file_after_public_channel_preflight(
            "my_channel", source, caption="کپشن تأییدشده"
        )



@pytest.mark.parametrize(
    ("filename", "payload", "expected_mime"),
    [
        ("cover.jpg", _image_bytes("JPEG"), "image/jpeg"),
        ("cover.jpeg", _image_bytes("JPEG"), "image/jpeg"),
        ("cover.png", _png_bytes(), "image/png"),
        ("cover.webp", _image_bytes("WEBP"), "image/webp"),
        ("animation.gif", _image_bytes("GIF"), "image/gif"),
        ("clip.mp4", _mp4_bytes(), "video/mp4"),
        ("guide.pdf", _pdf_bytes(), "application/pdf"),
    ],
)
def test_send_file_uploads_every_supported_media_type_with_matching_mime(
    tmp_path, filename, payload, expected_mime
):
    import hashlib

    token = "bot123456:abcdefghijklmnop"
    url = f"https://eitaayar.ir/api/{token}/sendFile"
    opener = FakeOpener(FakeResponse(json.dumps({
        "ok": True,
        "result": {
            "message_id": 94,
            "chat": {"id": -10, "username": "my_channel", "type": "public"},
            "caption": "کپشن تأییدشده",
        },
    }).encode(), url))
    source = tmp_path / filename
    source.write_bytes(payload)

    result = EitaaYarClient(token, opener=opener)._send_file_after_public_channel_preflight(
        "my_channel", source, caption="کپشن تأییدشده",
        expected_sha256=hashlib.sha256(payload).hexdigest(),
    )

    assert result.message_id == 94
    assert result.chat_username == "my_channel"
    assert b'name="file"; filename="attachment.' in opener.request.data
    assert f"Content-Type: {expected_mime}".encode("ascii") in opener.request.data
    assert b'name="caption"' in opener.request.data
    assert payload in opener.request.data



def test_send_file_missing_file_and_non_text_caption_are_preflight_failures(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener()
    client = EitaaYarClient(token, opener=opener)
    missing = tmp_path / "missing.png"

    with pytest.raises(EitaaYarPreflightError, match="فایل پیوست"):
        client._send_file_after_public_channel_preflight("my_channel", missing)
    assert opener.request is None

    source = tmp_path / "cover.png"
    source.write_bytes(_png_bytes())
    with pytest.raises(EitaaYarPreflightError, match="باید متن"):
        client._send_file_after_public_channel_preflight("my_channel", source, caption=None)
    assert opener.request is None



def test_token_destination_and_message_argument_errors_are_preflight_failures(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener()

    with pytest.raises(EitaaYarPreflightError, match="توکن ایتایار معتبر نیست"):
        EitaaYarClient("invalid", opener=opener)
    with pytest.raises(EitaaYarPreflightError, match="نام کاربری عمومی کانال"):
        EitaaYarClient.validate_chat_id("123456")
    with pytest.raises(EitaaYarPreflightError, match="شناسه عددی پذیرفته نیست"):
        EitaaYarClient.validate_chat_id("1234567")

    client = EitaaYarClient(token, opener=opener)
    with pytest.raises(EitaaYarPreflightError, match="بین ۱ تا ۴۰۰۰"):
        client._send_message_after_public_channel_preflight("my_channel", "")
    with pytest.raises(EitaaYarPreflightError, match="timestamp مثبت"):
        client._send_message_after_public_channel_preflight("my_channel", "متن معتبر", date=0)
    assert opener.request is None



def test_send_file_rejects_corrupt_image_before_network_request(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener()
    source = tmp_path / "broken.png"
    source.write_bytes(b"\x89PNG\r\n\x1a\n" + b"not a real image")
    with pytest.raises(EitaaYarPreflightError, match="رمزگشایی نشد"):
        EitaaYarClient(token, opener=opener)._send_file_after_public_channel_preflight("my_channel", source)
    assert opener.request is None


@pytest.mark.parametrize("returned_username", ["@@my_channel", "@@@my_channel", " my_channel", "my_channel "])
def test_send_message_rejects_noncanonical_returned_channel_username(returned_username):
    opener = FakeOpener(response({
        "ok": True,
        "result": {
            "message_id": 101,
            "chat": {"id": -10, "username": returned_username, "type": "public"},
            "text": "متن",
        },
    }, "sendMessage"))
    with pytest.raises(EitaaYarError, match="همان کانال عمومی"):
        EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)._send_message_after_public_channel_preflight(
            "my_channel", "متن"
        )


@pytest.mark.parametrize(
    "returned_username",
    ["@@my_channel", "@@@my_channel", " my_channel", "my_channel ", None, 123],
)
def test_send_file_rejects_noncanonical_returned_channel_username(tmp_path, returned_username):
    source = tmp_path / "cover.png"
    source.write_bytes(_png_bytes())
    opener = FakeOpener(response({
        "ok": True,
        "result": {
            "message_id": 102,
            "chat": {"id": -10, "username": returned_username, "type": "public"},
            "caption": "کپشن",
        },
    }, "sendFile"))
    with pytest.raises(EitaaYarError, match="همان کانال عمومی"):
        EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)._send_file_after_public_channel_preflight(
            "my_channel", source, caption="کپشن"
        )
