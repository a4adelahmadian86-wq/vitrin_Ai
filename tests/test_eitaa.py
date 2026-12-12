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


def test_first_eitaa_ingestion_requires_owner_sample_confirmation():
    from vitrin_ai.eitaa import ingest_visible_messages_with_owner_acceptance, VisibleMessage

    class Inbox:
        calls = 0
        def ingest(self, messages):
            self.calls += 1
            return {"inserted": len(messages), "duplicates": 0}

    inbox = Inbox()
    persisted = []
    prompts = []
    message = VisibleMessage("m1", "c1", "فرستنده", "سلام", "امروز", "private")

    result = ingest_visible_messages_with_owner_acceptance(
        inbox, [message], accepted_version=None, current_version="0.3.22",
        confirm=lambda preview: prompts.append(preview) or False,
        persist_acceptance=persisted.append,
    )
    assert result == {"inserted": 0, "duplicates": 0, "accepted": False}
    assert inbox.calls == 0
    assert persisted == []
    assert len(prompts) == 1
    assert "سلام" in prompts[0]


def test_eitaa_ingestion_persists_only_after_owner_accepts_sample():
    from vitrin_ai.eitaa import ingest_visible_messages_with_owner_acceptance, VisibleMessage

    class Inbox:
        calls = 0
        def ingest(self, messages):
            self.calls += 1
            return {"inserted": 1, "duplicates": 0}

    inbox = Inbox()
    persisted = []
    result = ingest_visible_messages_with_owner_acceptance(
        inbox, [VisibleMessage("m1", "c1", "مشتری", "قیمت؟")],
        accepted_version=None, current_version="0.3.22",
        confirm=lambda preview: True,
        persist_acceptance=persisted.append,
    )
    assert result == {"inserted": 1, "duplicates": 0, "accepted": True}
    assert inbox.calls == 1
    assert persisted == ["0.3.22"]


def test_eitaa_acceptance_is_version_scoped_and_empty_snapshot_never_ingests():
    from vitrin_ai.eitaa import ingest_visible_messages_with_owner_acceptance, VisibleMessage

    class Inbox:
        calls = 0
        def ingest(self, messages):
            self.calls += 1
            return {"inserted": len(messages), "duplicates": 0}

    inbox = Inbox()
    persisted = []
    prompts = []
    message = VisibleMessage("m1", "c1", "مشتری", "سلام")
    result = ingest_visible_messages_with_owner_acceptance(
        inbox, [message], accepted_version="0.3.22", current_version="0.3.22",
        confirm=lambda preview: prompts.append(preview) or False,
        persist_acceptance=persisted.append,
    )
    assert result["accepted"] is True
    assert inbox.calls == 1
    assert prompts == []
    assert persisted == []

    empty = ingest_visible_messages_with_owner_acceptance(
        inbox, [], accepted_version=None, current_version="0.3.22",
        confirm=lambda preview: prompts.append(preview) or True,
        persist_acceptance=persisted.append,
    )
    assert empty == {"inserted": 0, "duplicates": 0, "accepted": False}
    assert inbox.calls == 1


def test_public_research_navigation_rejects_unapproved_initial_targets():
    client = MarionetteClient()
    calls = []
    client.command = lambda *args, **kwargs: calls.append(args)

    for url in (
        "http://html.duckduckgo.com/html/?q=test",
        "https://duckduckgo.com/html/?q=test",
        "https://html.duckduckgo.com.evil.example/html/?q=test",
        "https://html.duckduckgo.com:8443/html/?q=test",
        "https://user@html.duckduckgo.com/html/?q=test",
        "https://html.duckduckgo.com/redirect",
    ):
        with pytest.raises(ValueError, match="صفحه جست‌وجوی مجاز"):
            client.navigate_public_research(url)

    assert calls == []


def test_public_research_navigation_rejects_off_site_redirect_before_reading_results():
    client = MarionetteClient()
    calls = []
    client.command = lambda *args, **kwargs: calls.append(args)
    client.execute_script = lambda script: "https://attacker.example/collect"

    with pytest.raises(ValueError, match="پس از هدایت"):
        client.navigate_public_research("https://html.duckduckgo.com/html/?q=public")

    assert calls == [("WebDriver:Navigate", {"url": "https://html.duckduckgo.com/html/?q=public"})]


def test_public_research_navigation_accepts_only_same_allowlisted_search_page():
    client = MarionetteClient()
    calls = []
    client.command = lambda *args, **kwargs: calls.append(args)
    client.execute_script = lambda script: "https://html.duckduckgo.com/html/?q=public"

    client.navigate_public_research("https://html.duckduckgo.com/html/?q=public")

    assert calls == [("WebDriver:Navigate", {"url": "https://html.duckduckgo.com/html/?q=public"})]


def test_public_page_navigation_rejects_private_and_reserved_targets_before_navigation(monkeypatch):
    client = MarionetteClient()
    calls = []
    client.command = lambda *args, **kwargs: calls.append(args)
    with pytest.raises(ValueError, match="عمومی HTTPS"):
        client.navigate_public_page("http://example.com/")
    with pytest.raises(ValueError, match="رزروشده"):
        client.navigate_public_page("https://127.0.0.1/")
    with pytest.raises(ValueError, match="عمومی HTTPS"):
        client.navigate_public_page("https://printer.internal/")
    assert calls == []


def test_public_page_navigation_rejects_dns_names_resolving_to_private_addresses(monkeypatch):
    monkeypatch.setattr(
        "vitrin_ai.eitaa.socket.getaddrinfo",
        lambda *args, **kwargs: [(2, 1, 6, "", ("192.168.1.20", 443))],
    )
    client = MarionetteClient()
    calls = []
    client.command = lambda *args, **kwargs: calls.append(args)
    with pytest.raises(ValueError, match="IP خصوصی"):
        client.navigate_public_page("https://public-looking.example.com/article")
    assert calls == []


def test_public_page_navigation_checks_redirect_destination(monkeypatch):
    monkeypatch.setattr(
        "vitrin_ai.eitaa.socket.getaddrinfo",
        lambda *args, **kwargs: [(2, 1, 6, "", ("93.184.216.34", 443))],
    )
    client = MarionetteClient()
    calls = []
    client.command = lambda *args, **kwargs: calls.append(args)
    client.execute_script = lambda script: "https://127.0.0.1/private"
    with pytest.raises(ValueError, match="IP خصوصی"):
        client.navigate_public_page("https://public.example.com/article")
    assert len(calls) == 1


def test_eitaa_navigation_rejects_lookalike_and_userinfo_urls():
    client = MarionetteClient()
    calls = []
    client.command = lambda *args, **kwargs: calls.append(args)
    for url in (
        "https://web.eitaa.com.evil.example/",
        "https://web.eitaa.com@evil.example/",
        "http://web.eitaa.com/",
        "https://web.eitaa.com:444/",
    ):
        with pytest.raises(ValueError, match="دامنه رسمی"):
            client.navigate(url)
    assert calls == []


def test_inspector_rejects_lookalike_eitaa_origins_before_reading_messages():
    from vitrin_ai.eitaa import inspect_eitaa_page

    class Client:
        calls = 0
        def execute_script(self, script):
            self.calls += 1
            return {"url": "https://web.eitaa.com.evil.example/", "ready": "complete"}

    client = Client()
    with pytest.raises(EitaaPageError, match="وب ایتا نیست"):
        inspect_eitaa_page(client)
    assert client.calls == 1



def test_channel_inspector_reports_only_page_chrome_and_channel_header():
    from vitrin_ai.eitaa import inspect_eitaa_channel_page, CHANNEL_PAGE_STATUS_SCRIPT

    class Client:
        def __init__(self):
            self.script = ""
        def execute_script(self, script):
            self.script = script
            return {
                "url": "https://web.eitaa.com/",
                "title": "Eitaa",
                "ready": "complete",
                "login_required": False,
                "app_shell_visible": True,
                "chat_header_visible": True,
                "channel_marker_visible": True,
                "channel_title": "کانال آزمایشی",
                "channel_id": "channel-1",
                "composer_visible": True,
            }

    client = Client()
    result = inspect_eitaa_channel_page(client)
    assert result["channel_verified"] is True
    assert result["channel_title"] == "کانال آزمایشی"
    assert "message-text" not in CHANNEL_PAGE_STATUS_SCRIPT
    assert "innerText" in CHANNEL_PAGE_STATUS_SCRIPT
    assert "querySelectorAll('.message" not in CHANNEL_PAGE_STATUS_SCRIPT


def test_channel_inspector_rejects_non_eitaa_origin_without_reading_dom():
    from vitrin_ai.eitaa import inspect_eitaa_channel_page

    class Client:
        calls = 0
        def execute_script(self, script):
            self.calls += 1
            return {"url": "https://web.eitaa.com.evil.example/", "ready": "complete"}

    client = Client()
    with pytest.raises(EitaaPageError, match="وب ایتا نیست"):
        inspect_eitaa_channel_page(client)
    assert client.calls == 1


def test_channel_inspector_distinguishes_login_and_unselected_channel():
    from vitrin_ai.eitaa import inspect_eitaa_channel_page

    class Client:
        def __init__(self, state):
            self.state = state
        def execute_script(self, script):
            return self.state

    base = {"url": "https://web.eitaa.com/", "ready": "complete"}
    login = inspect_eitaa_channel_page(Client({**base, "login_required": True}))
    assert login["login_required"] is True
    assert login["channel_verified"] is False

    unselected = inspect_eitaa_channel_page(Client({
        **base, "login_required": False, "app_shell_visible": True,
        "chat_header_visible": False, "channel_marker_visible": False,
    }))
    assert unselected["channel_verified"] is False


def test_channel_inspector_never_exposes_private_conversation_header_or_peer_id():
    from vitrin_ai.eitaa import inspect_eitaa_channel_page, CHANNEL_PAGE_STATUS_SCRIPT

    class Client:
        def execute_script(self, script):
            return {
                "url": "https://web.eitaa.com/",
                "title": "Eitaa",
                "ready": "complete",
                "login_required": False,
                "app_shell_visible": True,
                "chat_header_visible": True,
                "channel_marker_visible": False,
                "channel_title": "نام مخاطب خصوصی",
                "channel_id": "private-peer-123",
                "composer_visible": True,
            }

    result = inspect_eitaa_channel_page(Client())
    assert result["channel_verified"] is False
    assert result["channel_title"] == ""
    assert result["channel_id"] == ""
    assert "channelVerified && header" in CHANNEL_PAGE_STATUS_SCRIPT


def test_marionette_session_records_profile_and_can_open_new_tab():
    from vitrin_ai.eitaa import MarionetteClient

    client = MarionetteClient()
    calls = []

    def fake_command(name, params=None):
        calls.append((name, params or {}))
        if name == "WebDriver:NewSession":
            return {
                "sessionId": "session-1",
                "capabilities": {"moz:profile": "/tmp/vitrin-profile"},
            }
        if name == "WebDriver:NewWindow":
            return {"handle": "tab-2", "type": "tab"}
        return {}

    client.command = fake_command
    client.start_session()
    assert client.profile_path == "/tmp/vitrin-profile"
    assert client.open_new_tab() == "tab-2"
    assert calls[1] == ("WebDriver:NewWindow", {"type": "tab"})
    assert calls[2] == ("WebDriver:SwitchToWindow", {"handle": "tab-2"})
    client.end_session()


def test_execute_script_passes_explicit_webdriver_arguments():
    client = MarionetteClient()
    client.session_id = "session-1"
    calls = []
    client.command = lambda name, params=None: calls.append((name, params)) or {"value": "ok"}

    assert client.execute_script("return arguments[0]", ["safe prompt"]) == "ok"
    assert calls == [(
        "WebDriver:ExecuteScript",
        {"script": "return arguments[0]", "args": ["safe prompt"], "newSandbox": True},
    )]
