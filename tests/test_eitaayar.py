from __future__ import annotations

import io
import json
import urllib.error

import pytest

from vitrin_ai.eitaayar import (
    EitaaYarClient, EitaaYarError, _safe_multipart_filename,
    verify_eitaayar_destination,
)


class FakeResponse:
    def __init__(self, data, url):
        self.data = data
        self.url = url
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, size=-1): return self.data[:size]
    def geturl(self): return self.url


class FakeOpener:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.request = response, error, None
    def open(self, request, timeout):
        self.request = request
        if self.error:
            raise self.error
        return self.response


def response(payload, method, token="bot123456:abcdefghijklmnop"):
    url = f"https://eitaayar.ir/api/{token}/{method}"
    return FakeResponse(json.dumps(payload).encode(), url)


def test_token_and_chat_id_validation():
    with pytest.raises(EitaaYarError):
        EitaaYarClient("bad")
    with pytest.raises(EitaaYarError):
        EitaaYarClient.validate_chat_id("@bad channel")
    assert EitaaYarClient.validate_chat_id("@my_channel") == "my_channel"
    with pytest.raises(EitaaYarError, match="نام کاربری عمومی کانال"):
        EitaaYarClient.validate_chat_id("123456789")
    with pytest.raises(EitaaYarError, match="نام کاربری عمومی کانال"):
        EitaaYarClient.validate_chat_id("-100123456789")




def test_publishing_target_must_match_public_channel_profile():
    from vitrin_ai.eitaayar import validate_eitaayar_channel_target

    assert validate_eitaayar_channel_target("@my_channel", "MY_CHANNEL") == "my_channel"
    with pytest.raises(EitaaYarError, match="در مشخصات کانال ثبت کن"):
        validate_eitaayar_channel_target("my_channel", "")
    with pytest.raises(EitaaYarError, match="دقیقاً با نام کاربری عمومی"):
        validate_eitaayar_channel_target("other_channel", "my_channel")



def test_numeric_destinations_are_blocked_before_any_send_request(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener()
    client = EitaaYarClient(token, opener=opener)
    with pytest.raises(EitaaYarError, match="ارسال پیام شخصی"):
        client.send_message("123456789", "متن")
    source = tmp_path / "cover.png"
    source.write_bytes(b"image")
    with pytest.raises(EitaaYarError, match="ارسال پیام شخصی"):
        client.send_file("123456789", source)
    assert opener.request is None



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


def test_send_message_form_encodes_channel_and_verifies_response():
    opener = FakeOpener(response({"ok": True, "result": {
        "message_id": 88, "chat": {"id": -10, "username": "my_channel", "type": "public"},
        "text": "سلام کانال"
    }}, "sendMessage"))
    client = EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)
    sent = client.send_message("@my_channel", "سلام کانال", title="عنوان پست")
    assert sent.message_id == 88
    assert sent.chat_username == "my_channel"
    assert sent.chat_type == "public"
    assert b"chat_id=my_channel" in opener.request.data
    assert b"title=" in opener.request.data
    assert "عنوان پست".encode("utf-8") in opener.request.data
    assert b"%D8%B3%D9%84%D8%A7" in opener.request.data



def test_client_send_rejects_non_public_chat_response_without_retry():
    opener = FakeOpener(response({"ok": True, "result": {
        "message_id": 88, "chat": {"id": 123456, "username": "my_channel", "type": "private"},
        "text": "متن"
    }}, "sendMessage"))
    client = EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)
    with pytest.raises(EitaaYarError, match="عمومی‌بودن مقصد کانال"):
        client.send_message("my_channel", "متن")
    assert opener.request is not None




def test_client_file_send_rejects_private_chat_response_without_retry(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    url = f"https://eitaayar.ir/api/{token}/sendFile"
    opener = FakeOpener(FakeResponse(json.dumps({"ok": True, "result": {
        "message_id": 92, "chat": {"id": 123456, "username": "my_channel", "type": "private"},
        "caption": "کپشن"
    }}).encode(), url))
    source = tmp_path / "cover.png"
    source.write_bytes(b"image")
    client = EitaaYarClient(token, opener=opener)
    with pytest.raises(EitaaYarError, match="عمومی‌بودن مقصد کانال"):
        client.send_file("my_channel", source, caption="کپشن")
    assert opener.request is not None



def test_send_message_rejects_non_success_and_text_mismatch():
    opener = FakeOpener(response({"ok": False, "description": "denied"}, "sendMessage"))
    client = EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)
    with pytest.raises(EitaaYarError):
        client.send_message("my_channel", "سلام")
    opener = FakeOpener(response({"ok": True, "result": {
        "message_id": 88, "chat": {"username": "my_channel", "type": "public"}, "text": "متن دیگر"
    }}, "sendMessage"))
    with pytest.raises(EitaaYarError):
        EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener).send_message(
            "my_channel", "متن تأییدشده"
        )


def test_timeout_is_not_retried_and_reported_ambiguous():
    opener = FakeOpener(error=TimeoutError())
    client = EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)
    with pytest.raises(EitaaYarError, match="نتیجه عملیات نامشخص"):
        client.send_message("my_channel", "متن")
    assert opener.request is not None


def test_redirect_is_not_followed():
    opener = FakeOpener(error=urllib.error.URLError("redirect refused"))
    client = EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)
    with pytest.raises(EitaaYarError):
        client.get_me()


def test_send_file_uses_multipart_and_returns_message_identity(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    url = f"https://eitaayar.ir/api/{token}/sendFile"
    opener = FakeOpener(FakeResponse(json.dumps({"ok": True, "result": {
        "message_id": 91, "chat": {"id": -10, "username": "my_channel", "type": "public"}
    }}).encode(), url))
    source = tmp_path / "cover.png"
    source.write_bytes(b"fake-image")
    result = EitaaYarClient(token, opener=opener).send_file(
        "@my_channel", source, caption="کپشن", title="عنوان پست"
    )
    assert result.message_id == 91
    assert result.chat_username == "my_channel"
    assert result.chat_type == "public"
    assert b'name="chat_id"' in opener.request.data
    assert b'name="title"' in opener.request.data
    assert "عنوان پست".encode("utf-8") in opener.request.data
    assert b'name="file"; filename="cover.png"' in opener.request.data
    assert b"fake-image" in opener.request.data
    assert "multipart/form-data" in opener.request.get_header("Content-type")


def test_send_file_rejects_long_caption_and_empty_file(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener(FakeResponse(b'{"ok":true,"result":{}}',
                                     f"https://eitaayar.ir/api/{token}/sendFile"))
    client = EitaaYarClient(token, opener=opener)
    source = tmp_path / "cover.png"
    source.write_bytes(b"x")
    with pytest.raises(EitaaYarError, match="۱۰۰۰ نویسه"):
        client.send_file("my_channel", source, caption="x" * 1001)
    source.write_bytes(b"")
    with pytest.raises(EitaaYarError, match="۲۰ مگابایت"):
        client.send_file("my_channel", source)



def test_send_file_supports_native_server_scheduling(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    url = f"https://eitaayar.ir/api/{token}/sendFile"
    opener = FakeOpener(FakeResponse(json.dumps({"ok": True, "result": {
        "message_id": 91, "chat": {"id": -100123456789, "username": "my_channel", "type": "public"},
        "caption": "کپشن زمان‌بندی‌شده"
    }}).encode(), url))
    source = tmp_path / "cover.png"
    source.write_bytes(b"image")
    result = EitaaYarClient(token, opener=opener).send_file(
        "my_channel", source, caption="کپشن زمان‌بندی‌شده",
        title="عنوان رسانه", date=1790000000
    )
    assert result.message_id == 91
    assert b'name="title"' in opener.request.data
    assert "عنوان رسانه".encode("utf-8") in opener.request.data
    assert b'name="date"' in opener.request.data
    assert b"1790000000" in opener.request.data
    verify_eitaayar_destination("my_channel", result)


def test_destination_verification_requires_public_channel_type_and_exact_username():
    from vitrin_ai.eitaayar import EitaaYarSendResult
    public_result = EitaaYarSendResult(
        1, -10, "my_channel", "text", {}, chat_type="public"
    )
    verify_eitaayar_destination("@my_channel", public_result)
    verify_eitaayar_destination("@MY_CHANNEL", public_result)
    with pytest.raises(EitaaYarError, match="نام کاربری مقصد"):
        verify_eitaayar_destination("other_channel", public_result)

    private_result = EitaaYarSendResult(
        1, 123456, "my_channel", "text", {}, chat_type="private"
    )
    with pytest.raises(EitaaYarError, match="عمومی‌بودن مقصد کانال"):
        verify_eitaayar_destination("my_channel", private_result)

    with pytest.raises(EitaaYarError, match="نام کاربری عمومی کانال"):
        verify_eitaayar_destination("123456789", public_result)



def test_send_message_rejects_missing_message_id_and_invalid_title():
    token = "bot123456:abcdefghijklmnop"
    opener = FakeOpener(response({"ok": True, "result": {
        "chat": {"id": -10, "username": "my_channel", "type": "public"}, "text": "سلام"
    }}, "sendMessage"))
    client = EitaaYarClient(token, opener=opener)
    with pytest.raises(EitaaYarError, match="شناسه پیام معتبر"):
        client.send_message("my_channel", "سلام")
    with pytest.raises(EitaaYarError, match="عنوان انتشار"):
        client.send_message("my_channel", "سلام", title="x" * 256)


def test_send_file_rejects_missing_message_id(tmp_path):
    token = "bot123456:abcdefghijklmnop"
    url = f"https://eitaayar.ir/api/{token}/sendFile"
    opener = FakeOpener(FakeResponse(json.dumps({"ok": True, "result": {
        "chat": {"id": -10, "username": "my_channel", "type": "public"}, "caption": "کپشن"
    }}).encode(), url))
    source = tmp_path / "cover.png"
    source.write_bytes(b"image")
    client = EitaaYarClient(token, opener=opener)
    with pytest.raises(EitaaYarError, match="شناسه پیام معتبر"):
        client.send_file("my_channel", source, caption="کپشن")




def test_multipart_filename_rejects_header_injection_characters():
    cleaned = _safe_multipart_filename('cover"\\name.png\r\nX-Evil: yes')
    assert '"' not in cleaned
    assert "\\" not in cleaned
    assert "\r" not in cleaned
    assert "\n" not in cleaned
    assert cleaned.endswith("name.png__X-Evil: yes")


def test_multipart_filename_handles_windows_paths_and_control_chars():
    assert _safe_multipart_filename(r"C:\Users\owner\Desktop\photo.png") == "photo.png"
    cleaned = _safe_multipart_filename("bad\tname.png")
    assert "\t" not in cleaned
    assert cleaned == "bad_name.png"

    cleaned = _safe_multipart_filename("bad\x7fname.png")
    assert "\x7f" not in cleaned
    assert cleaned == "bad_name.png"

    cleaned = _safe_multipart_filename("bad\x85name.png")
    assert "\x85" not in cleaned
    assert cleaned == "bad_name.png"




def test_send_file_checks_approved_sha256_before_upload(tmp_path):
    import hashlib

    token = "bot123456:abcdefghijklmnop"
    source = tmp_path / "cover.png"
    source.write_bytes(b"approved-image-bytes")
    digest = hashlib.sha256(b"approved-image-bytes").hexdigest()
    url = f"https://eitaayar.ir/api/{token}/sendFile"
    opener = FakeOpener(FakeResponse(json.dumps({"ok": True, "result": {
        "message_id": 99, "chat": {"id": -10, "username": "my_channel", "type": "public"},
        "caption": "کپشن"
    }}).encode(), url))
    result = EitaaYarClient(token, opener=opener).send_file(
        "my_channel", source, caption="کپشن", expected_sha256=digest,
        filename="original-cover.png",
    )
    assert result.message_id == 99
    assert b"approved-image-bytes" in opener.request.data
    assert b'filename="original-cover.png"' in opener.request.data

    source.write_bytes(b"changed-image-bytes")
    blocked_opener = FakeOpener(FakeResponse(b"", url))
    with pytest.raises(EitaaYarError, match="هش نسخه تأییدشده"):
        EitaaYarClient(token, opener=blocked_opener).send_file(
            "my_channel", source, caption="کپشن", expected_sha256=digest
        )
    assert blocked_opener.request is None

    with pytest.raises(EitaaYarError, match="هش تأییدشده"):
        EitaaYarClient(token, opener=FakeOpener()).send_file(
            "my_channel", source, expected_sha256="not-a-sha256"
        )


def test_send_file_enforces_upload_limit_even_if_file_grows_after_stat(tmp_path, monkeypatch):
    import io
    from pathlib import Path

    token = "bot123456:abcdefghijklmnop"
    source = tmp_path / "growing.png"
    source.write_bytes(b"x")
    original_open = Path.open

    def growing_open(path, *args, **kwargs):
        if path == source and args and args[0] == "rb":
            return io.BytesIO(b"x" * (20 * 1024 * 1024 + 1))
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", growing_open)
    opener = FakeOpener()
    with pytest.raises(EitaaYarError, match="۲۰ مگابایت"):
        EitaaYarClient(token, opener=opener).send_file("my_channel", source)
    assert opener.request is None
