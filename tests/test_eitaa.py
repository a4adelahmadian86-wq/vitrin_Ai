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


def test_inbox_persists_and_deduplicates_messages(tmp_path):
    from vitrin_ai.eitaa import EitaaInbox, VisibleMessage
    from vitrin_ai.store import Store

    store = Store(tmp_path / "vitrin.sqlite3")
    inbox = EitaaInbox(store)
    msg = VisibleMessage("m-1", "chat-1", "مشتری", "قیمت چقدر است؟", "2026-11-23", "private")
    assert inbox.ingest([msg, msg]) == {"inserted": 1, "duplicates": 1}
    records = inbox.list_messages(review_status="unreviewed")
    assert len(records) == 1
    assert records[0]["category"] == "customer_request"
    inbox.mark_reviewed(records[0]["id"])
    assert inbox.list_messages(review_status="unreviewed") == []
    assert inbox.list_messages(review_status="reviewed")[0]["review_status"] == "reviewed"
    store.close()


def test_inbox_rejects_invalid_review_state(tmp_path):
    from vitrin_ai.eitaa import EitaaInbox
    from vitrin_ai.store import Store

    store = Store(tmp_path / "vitrin.sqlite3")
    inbox = EitaaInbox(store)
    with pytest.raises(ValueError, match="وضعیت بازبینی"):
        inbox.list_messages(review_status="sent")
    store.close()


def test_inbox_deduplicates_fallback_messages_without_dom_id(tmp_path):
    from vitrin_ai.eitaa import EitaaInbox, VisibleMessage
    from vitrin_ai.store import Store

    store = Store(tmp_path / "vitrin.sqlite3")
    inbox = EitaaInbox(store)
    msg = VisibleMessage("", "chat-1", "مشتری", "پیام بدون شناسه", "", "unknown")
    assert inbox.ingest([msg]) == {"inserted": 1, "duplicates": 0}
    assert inbox.ingest([msg]) == {"inserted": 0, "duplicates": 1}
    store.close()


def test_inspector_requires_official_eitaa_origin():
    from vitrin_ai.eitaa import inspect_eitaa_page
    class Client:
        def execute_script(self, script):
            return {"url": "https://example.com/", "ready": "complete"}
    with pytest.raises(EitaaPageError, match="وب ایتا نیست"):
        inspect_eitaa_page(Client())


def test_inspector_reads_only_after_page_guard():
    from vitrin_ai.eitaa import inspect_eitaa_page
    class Client:
        calls = 0
        def execute_script(self, script):
            self.calls += 1
            if self.calls == 1:
                return {"url": "https://web.eitaa.com/", "ready": "complete"}
            return [{"message_id": "m1", "text": "سلام", "conversation": "c1"}]
    client = Client()
    assert inspect_eitaa_page(client)[0].text == "سلام"
    assert client.calls == 2
