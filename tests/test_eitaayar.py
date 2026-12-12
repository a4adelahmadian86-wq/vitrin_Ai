from __future__ import annotations

import json

import pytest

from vitrin_ai.eitaayar import (
    EitaaYarClient,
    EitaaYarError,
    EitaaYarPreflightError,
    _safe_upload_filename,
)


TOKEN = "bot123456:abcdefghijklmnop"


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
        self.response = response
        self.error = error
        self.calls = 0
        self.request = None

    def open(self, request, timeout):
        self.calls += 1
        self.request = request
        if self.error is not None:
            raise self.error
        if self.response is None:
            raise AssertionError("outbound send must be blocked before network I/O")
        return self.response


def response(payload, method="getMe"):
    url = f"https://eitaayar.ir/api/{TOKEN}/{method}"
    return FakeResponse(json.dumps(payload).encode("utf-8"), url)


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


def test_get_me_uses_documented_no_send_endpoint_and_parses_bot():
    opener = FakeOpener(response({"ok": True, "result": {
        "id": 42, "username": "vitrin_bot", "first_name": "Vitrin"
    }}))
    bot = EitaaYarClient(TOKEN, opener=opener).get_me()
    assert bot.bot_id == 42
    assert bot.username == "vitrin_bot"
    assert opener.calls == 1
    assert opener.request.full_url.endswith("/getMe")
    assert opener.request.get_method() == "POST"


def test_get_me_network_failure_is_reported_as_diagnostic_not_ambiguous():
    import urllib.error

    opener = FakeOpener(error=TimeoutError())
    client = EitaaYarClient(TOKEN, opener=opener)
    with pytest.raises(EitaaYarError, match="بررسی تشخیصی اتصال ناموفق بود"):
        client.get_me()
    assert opener.calls == 1
    assert opener.request is not None


@pytest.mark.parametrize("destination", ["my_channel", "@my_channel"])
def test_text_send_is_blocked_before_any_network_request(destination):
    opener = FakeOpener()
    client = EitaaYarClient(TOKEN, opener=opener)
    with pytest.raises(EitaaYarPreflightError, match="انتشار ایتایار در این نسخه غیرفعال است"):
        client.send_message(destination, "سلام کانال")
    assert opener.calls == 0
    assert opener.request is None


@pytest.mark.parametrize("method", ["sendMessage", "sendFile", "getChat"])
def test_low_level_request_allowlist_blocks_every_method_except_getme(method):
    opener = FakeOpener()
    client = EitaaYarClient(TOKEN, opener=opener)
    with pytest.raises(EitaaYarPreflightError, match="فقط getMe"):
        client._request(method, {"chat_id": "my_channel", "text": "سلام"})
    assert opener.calls == 0
    assert opener.request is None


def test_private_text_transport_cannot_bypass_public_method_guard():
    opener = FakeOpener()
    client = EitaaYarClient(TOKEN, opener=opener)
    with pytest.raises(EitaaYarPreflightError, match="هیچ درخواست ارسال انجام نشد"):
        client._send_message_after_public_channel_preflight("my_channel", "سلام کانال")
    assert opener.calls == 0
    assert opener.request is None


def test_file_send_is_blocked_before_reading_file_or_network(tmp_path):
    opener = FakeOpener()
    client = EitaaYarClient(TOKEN, opener=opener)
    missing = tmp_path / "must-not-be-opened.png"
    with pytest.raises(EitaaYarPreflightError, match="انتشار رسانه در ایتایار در این نسخه غیرفعال است"):
        client.send_file("my_channel", missing, caption="کپشن")
    assert opener.calls == 0
    assert opener.request is None


def test_private_file_transport_cannot_bypass_public_method_guard(tmp_path):
    opener = FakeOpener()
    client = EitaaYarClient(TOKEN, opener=opener)
    with pytest.raises(EitaaYarPreflightError, match="هیچ درخواست یا فایلی ارسال نشد"):
        client._send_file_after_public_channel_preflight("my_channel", tmp_path / "missing.png")
    assert opener.calls == 0
    assert opener.request is None


def test_upload_filename_sanitizer_rejects_header_injection():
    assert _safe_upload_filename('cover"\r\nX-Injected: yes.png') == "attachment.png"
    assert _safe_upload_filename("payload.bad-extension-with-unsafe-chars!") == "attachment.bin"
