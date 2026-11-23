from __future__ import annotations

import json

import pytest

from vitrin_ai.eitaa import (
    EitaaConnectionError, EitaaPageError, MarionetteClient,
    assess_message, parse_visible_messages,
)


class FakeSocket:
    def __init__(self, incoming: bytes):
        self.incoming = bytearray(incoming)
        self.sent = bytearray()
    def recv(self, count: int) -> bytes:
        chunk = bytes(self.incoming[:count])
        del self.incoming[:count]
        return chunk
    def sendall(self, data: bytes) -> None:
        self.sent.extend(data)
    def close(self) -> None:
        pass


def packet(value):
    body = json.dumps(value).encode()
    return str(len(body)).encode() + b":" + body


def test_marionette_framing_and_message_id_validation():
    sock = FakeSocket(packet([1, 1, None, {"value": "ok"}]))
    client = MarionetteClient()
    client.sock = sock
    assert client.command("WebDriver:ExecuteScript", {}) == {"value": "ok"}
    assert json.loads(bytes(sock.sent).split(b":", 1)[1]) == [
        0, 1, "WebDriver:ExecuteScript", {}
    ]


def test_marionette_rejects_mismatched_response_id():
    client = MarionetteClient()
    client.sock = FakeSocket(packet([1, 99, None, {}]))
    with pytest.raises(EitaaConnectionError, match="شناسه پاسخ"):
        client.command("WebDriver:ExecuteScript", {})


def test_marionette_rejects_malformed_frame():
    client = MarionetteClient()
    client.sock = FakeSocket(b"x:")
    with pytest.raises(EitaaConnectionError, match="قالب"):
        client._receive()


def test_parse_visible_messages_keeps_only_nonempty_text():
    result = parse_visible_messages([
        {"message_id": "1", "text": " سلام ", "sender": "مشتری"},
        {"message_id": "2", "text": "  "},
        "invalid",
    ])
    assert len(result) == 1
    assert result[0].text == "سلام"
    assert result[0].sender == "مشتری"


def test_parse_visible_messages_rejects_unknown_shape():
    with pytest.raises(EitaaPageError):
        parse_visible_messages({"unexpected": True})


def test_persian_rule_triage_is_explicit_and_non_llm():
    assert assess_message("قیمت این خدمت چقدر است؟").category == "customer_request"
    assert assess_message("فوری لطفاً امروز تماس بگیرید").urgency == "high"
    assert assess_message("جایزه رایگان روی لینک کلیک").category == "spam_candidate"
    assert assess_message("سلام وقت بخیر").needs_reply is False
