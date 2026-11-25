from __future__ import annotations

import io
import json
import urllib.error

import pytest

from vitrin_ai.eitaayar import EitaaYarClient, EitaaYarError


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
        "message_id": 88, "chat": {"id": -10, "username": "my_channel"},
        "text": "سلام کانال"
    }}, "sendMessage"))
    client = EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)
    sent = client.send_message("@my_channel", "سلام کانال")
    assert sent.message_id == 88
    assert sent.chat_username == "my_channel"
    assert b"chat_id=my_channel" in opener.request.data
    assert b"%D8%B3%D9%84%D8%A7" in opener.request.data


def test_send_message_rejects_non_success_and_text_mismatch():
    opener = FakeOpener(response({"ok": False, "description": "denied"}, "sendMessage"))
    client = EitaaYarClient("bot123456:abcdefghijklmnop", opener=opener)
    with pytest.raises(EitaaYarError):
        client.send_message("my_channel", "سلام")
    opener = FakeOpener(response({"ok": True, "result": {
        "message_id": 88, "chat": {"username": "my_channel"}, "text": "متن دیگر"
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
