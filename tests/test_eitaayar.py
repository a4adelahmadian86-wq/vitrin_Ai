import io
import json
import urllib.request

import pytest

from vitrin_ai.eitaayar import (
    EitaaYarClient,
    EitaaYarError,
    EitaaYarPreflightError,
)


TOKEN = "0123456789abcdef"


class FakeResponse:
    def __init__(self, payload, url):
        self.payload = json.dumps(payload).encode("utf-8")
        self.url = url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.payload[:size]

    def geturl(self):
        return self.url


class FakeOpener:
    def __init__(self, payload):
        self.payload = payload
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        return FakeResponse(self.payload, request.full_url)


def test_token_and_public_username_validation():
    assert EitaaYarClient.validate_token(TOKEN) == TOKEN
    assert EitaaYarClient.validate_chat_id("@vitrin_Ai") == "vitrin_Ai"
    assert EitaaYarClient.validate_chat_id("vitrin_Ai") == "vitrin_Ai"
    for value in ("", "123456", "user@example.com", "two words", "a/b"):
        with pytest.raises(EitaaYarPreflightError):
            EitaaYarClient.validate_chat_id(value)


def test_get_me_uses_the_only_allowed_no_send_endpoint():
    opener = FakeOpener({
        "ok": True,
        "result": {
            "id": 123,
            "is_bot": True,
            "first_name": "Vitrin",
            "username": "vitrin_bot",
        },
    })
    client = EitaaYarClient(TOKEN, opener=opener)

    bot = client.get_me()

    assert bot.username == "vitrin_bot"
    assert bot.bot_id == 123
    assert len(opener.requests) == 1
    request, _ = opener.requests[0]
    assert request.full_url.endswith("/getMe")
    assert request.get_method() == "POST"


@pytest.mark.parametrize("method", ["sendMessage", "sendFile", "getChat", "deleteMessage"])
def test_low_level_request_rejects_every_non_diagnostic_method_before_network(method):
    opener = FakeOpener({"ok": True, "result": {}})
    client = EitaaYarClient(TOKEN, opener=opener)

    with pytest.raises(EitaaYarPreflightError, match="فقط getMe"):
        client._request(method, {"chat_id": "vitrin_Ai"})

    assert opener.requests == []


def test_text_send_is_blocked_before_network():
    opener = FakeOpener({"ok": True, "result": {}})
    client = EitaaYarClient(TOKEN, opener=opener)

    with pytest.raises(EitaaYarPreflightError, match="انتشار متن ایتایار"):
        client.send_message("vitrin_Ai", "این پیام نباید ارسال شود")

    assert opener.requests == []


def test_file_send_is_blocked_before_file_access_or_network(tmp_path, monkeypatch):
    client = EitaaYarClient(TOKEN, opener=FakeOpener({"ok": True, "result": {}}))
    missing = tmp_path / "must-not-be-read.png"

    def forbidden_read(*args, **kwargs):
        raise AssertionError("file access must not occur while outbound delivery is disabled")

    monkeypatch.setattr("pathlib.Path.read_bytes", forbidden_read)

    with pytest.raises(EitaaYarPreflightError, match="انتشار فایل ایتایار"):
        client.send_file("vitrin_Ai", missing)

    assert client._opener.requests == []


def test_outbound_publication_feature_flag_is_off():
    assert EitaaYarClient.OUTBOUND_PUBLICATION_ENABLED is False
