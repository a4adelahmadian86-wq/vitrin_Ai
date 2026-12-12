from __future__ import annotations

import threading
from types import SimpleNamespace

from vitrin_ai import desktop


class FakeVar:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class FakeLabel:
    def __init__(self):
        self.text = ""

    def configure(self, **kwargs):
        self.text = kwargs.get("text", self.text)


class FakeProgress:
    def __init__(self):
        self.started = False

    def start(self, interval):
        self.started = True

    def stop(self):
        self.started = False


class QueuedRoot:
    def __init__(self):
        self.callbacks = []
        self.callback_ready = threading.Event()

    def clipboard_clear(self):
        pass

    def clipboard_append(self, value):
        self.clipboard = value

    def update(self):
        pass

    def after(self, delay, callback):
        self.callbacks.append(callback)
        self.callback_ready.set()


def test_dispatch_uses_visible_chatgpt_automation_when_one_time_consent_is_saved():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    prompt = "prepared channel mission prompt"
    started = []
    app._chatgpt_web_running = set()
    app.missions = SimpleNamespace(get=lambda mission_id: {
        "id": mission_id, "scope": "channel_content", "status": "waiting_for_executor"
    })
    app.web_handoff = SimpleNamespace(prepare=lambda mission_id, provider: prompt)
    app.root = QueuedRoot()
    app.mission_tree = SimpleNamespace(exists=lambda mission_id: False)
    app._chatgpt_web_auto_send_enabled = lambda: True
    app.ai_provider_id = "chatgpt"
    app._start_chatgpt_web_execution = lambda mission_id, value: started.append((mission_id, value))

    assert app._dispatch_mission("mission-1") is True
    assert app.root.clipboard == prompt
    assert started == [("mission-1", prompt)]


def test_dispatch_keeps_manual_handoff_when_auto_consent_is_disabled(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    prompt = "manual mission prompt"
    app._chatgpt_web_running = set()
    app.missions = SimpleNamespace(get=lambda mission_id: {
        "id": mission_id, "scope": "channel_content", "status": "waiting_for_executor"
    })
    app.web_handoff = SimpleNamespace(prepare=lambda mission_id, provider: prompt)
    app.root = QueuedRoot()
    app.mission_tree = SimpleNamespace(exists=lambda mission_id: False)
    app._chatgpt_web_auto_send_enabled = lambda: False
    app.ai_provider_id = "chatgpt"
    app.open_browser = lambda url: True
    messages = []
    monkeypatch.setattr(desktop.messagebox, "showinfo", lambda *args, **kwargs: messages.append(args))

    assert app._dispatch_mission("mission-2") is True
    assert app.root.clipboard == prompt
    assert messages and "پرامپت آماده است" in messages[0][0]


def test_auto_send_consent_is_saved_only_after_explicit_confirmation(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.chatgpt_web_auto_send_var = FakeVar(True)
    saved = []
    app.store = SimpleNamespace(set_setting=lambda key, value: saved.append((key, value)))
    app.root = object()
    app.chatgpt_web_consent_status = FakeLabel()
    monkeypatch.setattr(desktop.messagebox, "askyesno", lambda *args, **kwargs: False)

    app._save_chatgpt_web_auto_send_consent()

    assert app.chatgpt_web_auto_send_var.get() is False
    assert saved == []


def test_auto_send_consent_persists_after_confirmation(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.chatgpt_web_auto_send_var = FakeVar(True)
    saved = []
    app.store = SimpleNamespace(set_setting=lambda key, value: saved.append((key, value)))
    app.root = object()
    app.chatgpt_web_consent_status = FakeLabel()
    monkeypatch.setattr(desktop.messagebox, "askyesno", lambda *args, **kwargs: True)

    app._save_chatgpt_web_auto_send_consent()

    assert saved == [("chatgpt_web_auto_send", "1")]
    assert "فعال است" in app.chatgpt_web_consent_status.text


def test_chatgpt_response_is_imported_on_the_ui_owner_thread(monkeypatch):
    main_thread_id = threading.get_ident()
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = QueuedRoot()
    app.browser = object()
    app.web_handoff = SimpleNamespace(
        deliver=lambda mission_id, response: (
            app.delivered_threads.append(threading.get_ident())
            or {"artifact_sha256": "a" * 64}
        )
    )
    app.delivered_threads = []
    app._chatgpt_web_running = set()
    app._chatgpt_cancel_events = {}
    app._closing = False
    app.mission_status = FakeLabel()
    app.mission_progress = FakeProgress()
    app.chatgpt_stop_button = SimpleNamespace(configure=lambda **kwargs: None)
    app.start_button = SimpleNamespace(configure=lambda **kwargs: None)
    app.refresh_missions = lambda: None
    app.refresh = lambda: None
    app._save_delivery_to_content_library = lambda mission_id, result: "draft-1"
    monkeypatch.setattr(
        desktop,
        "ChatGPTWebAutomation",
        lambda browser: SimpleNamespace(run=lambda *args, **kwargs: "complete response"),
    )
    monkeypatch.setattr(desktop.messagebox, "showinfo", lambda *args, **kwargs: None)

    app._start_chatgpt_web_execution("mission-3", "prompt")

    assert app.root.callback_ready.wait(timeout=5)
    assert app.delivered_threads == []
    callback = app.root.callbacks.pop(0)
    callback()

    assert app.delivered_threads == [main_thread_id]
    assert app._chatgpt_web_running == set()
    assert app.mission_progress.started is False
