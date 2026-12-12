from __future__ import annotations

import threading
from types import SimpleNamespace

import pytest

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
        self.clipboard = ""

    def clipboard_append(self, value):
        self.clipboard = value

    def update(self):
        pass

    def after(self, delay, callback):
        self.callbacks.append(callback)
        self.callback_ready.set()


class FakeButton:
    def __init__(self):
        self.state = ""

    def configure(self, **kwargs):
        self.state = kwargs.get("state", self.state)


def test_background_research_keeps_start_disabled_and_progress_visible():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._chatgpt_web_running = set()
    app._research_running = {"mission-1"}
    app._api_mission_running = set()
    app._public_channel_read_running = False
    app.mission_progress = FakeProgress()
    app.start_button = FakeButton()
    app.chatgpt_stop_button = FakeButton()

    app._sync_mission_activity()

    assert app.mission_progress.started is True
    assert app.start_button.state == "disabled"
    assert app.chatgpt_stop_button.state == "disabled"

    app._research_running.clear()
    app._sync_mission_activity()

    assert app.mission_progress.started is False
    assert app.start_button.state == "normal"

    app._chatgpt_web_running.add("mission-2")
    app._sync_mission_activity()

    assert app.mission_progress.started is True
    assert app.start_button.state == "disabled"
    assert app.chatgpt_stop_button.state == "normal"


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
    assert not hasattr(app.root, "clipboard")
    assert started == [("mission-1", prompt)]


def test_prior_automatic_submission_attempt_routes_to_manual_without_resending(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    prompt = "same mission prompt"
    app._chatgpt_web_running = set()
    app.missions = SimpleNamespace(
        get=lambda mission_id: {"id": mission_id, "scope": "channel_content"},
        has_event=lambda mission_id, event_type: True,
        record_event=lambda *args: pytest.fail("must not record a second attempt"),
    )
    app.web_handoff = SimpleNamespace(prepare=lambda mission_id, provider: prompt)
    app.root = QueuedRoot()
    app.mission_tree = SimpleNamespace(exists=lambda mission_id: False)
    app.ai_provider_id = "chatgpt"
    app.open_browser = lambda url, **kwargs: True
    app._confirm_chatgpt_web_auto_send_for_first_run = lambda mission_id: pytest.fail(
        "prior ambiguous attempt must bypass automatic send confirmation"
    )
    messages = []
    monkeypatch.setattr(desktop.messagebox, "showinfo", lambda *args, **kwargs: messages.append(args))

    assert app._dispatch_mission("mission-retry") is True
    assert app.root.clipboard == prompt
    assert messages and "قبلاً ثبت شده است" in messages[0][1]
    assert "دوباره نفرست" in messages[0][1]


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
    app.open_browser = lambda url, **kwargs: True
    messages = []
    monkeypatch.setattr(desktop.messagebox, "askyesno", lambda *args, **kwargs: False)
    monkeypatch.setattr(desktop.messagebox, "showinfo", lambda *args, **kwargs: messages.append(args))

    assert app._dispatch_mission("mission-2") is True
    assert app.root.clipboard == prompt
    assert messages and "پرامپت آماده است" in messages[0][0]




def test_first_start_requests_explicit_consent_then_uses_visible_chatgpt_automation(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    prompt = "prepared channel mission prompt"
    started = []
    saved = []
    app._chatgpt_web_running = set()
    app.missions = SimpleNamespace(get=lambda mission_id: {
        "id": mission_id, "scope": "channel_content", "status": "waiting_for_executor"
    })
    app.web_handoff = SimpleNamespace(prepare=lambda mission_id, provider: prompt)
    app.root = QueuedRoot()
    app.mission_tree = SimpleNamespace(exists=lambda mission_id: False)
    app._chatgpt_web_auto_send_enabled = lambda: False
    app.ai_provider_id = "chatgpt"
    app.store = SimpleNamespace(set_setting=lambda key, value: saved.append((key, value)))
    app.chatgpt_web_auto_send_var = FakeVar(False)
    app.chatgpt_web_consent_status = FakeLabel()
    app._start_chatgpt_web_execution = lambda mission_id, value: started.append((mission_id, value))
    monkeypatch.setattr(desktop.messagebox, "askyesno", lambda *args, **kwargs: True)

    assert app._dispatch_mission("mission-first-run") is True

    assert saved == [("chatgpt_web_auto_send", "1")]
    assert app.chatgpt_web_auto_send_var.get() is True
    assert "فعال است" in app.chatgpt_web_consent_status.text
    assert started == [("mission-first-run", prompt)]
    assert not hasattr(app.root, "clipboard")


def test_declining_first_start_consent_keeps_the_manual_handoff(monkeypatch):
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
    app.store = SimpleNamespace(set_setting=lambda *args: (_ for _ in ()).throw(AssertionError("consent must not persist")))
    app.open_browser = lambda url, **kwargs: True
    monkeypatch.setattr(desktop.messagebox, "askyesno", lambda *args, **kwargs: False)
    monkeypatch.setattr(desktop.messagebox, "showinfo", lambda *args, **kwargs: None)

    assert app._dispatch_mission("mission-declined") is True
    assert app.root.clipboard == prompt



def test_first_run_consent_is_requested_before_firefox_research_starts(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    events = []
    app._research_running = set()
    app.ai_provider_id = "chatgpt"
    app._chatgpt_web_auto_send_enabled = lambda: False
    app.root = object()
    app.store = SimpleNamespace(set_setting=lambda key, value: events.append(("saved", key, value)))
    app.mission_status = FakeLabel()
    app._chatgpt_first_run_consent_decisions = {}
    app.missions = SimpleNamespace(get=lambda mission_id: {"id": mission_id, "scope": "channel_content"})
    app.operations = SimpleNamespace(get_channel_profile=lambda: {"channel_name": "ویترین"})
    app._sync_mission_activity = lambda: None
    monkeypatch.setattr(desktop, "build_channel_research_queries", lambda *args, **kwargs: ["query"])

    class DeferredThread:
        def __init__(self, *, target, name=None, daemon):
            self.target = target
            self.name = name
            self.daemon = daemon

        def start(self):
            events.append(("thread-start", self.name))

    monkeypatch.setattr(desktop.threading, "Thread", DeferredThread)
    monkeypatch.setattr(
        desktop.messagebox,
        "askyesno",
        lambda *args, **kwargs: events.append(("consent-dialog",)) or True,
    )

    app._collect_public_research_before_approval("mission-before-research", for_groq=False)

    assert events[0] == ("consent-dialog",)
    assert events[1] == ("saved", "chatgpt_web_auto_send", "1")
    assert events[2][0] == "thread-start"
    assert app._chatgpt_first_run_consent_decisions["mission-before-research"] is True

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



def test_known_pre_submit_failure_releases_attempt_and_copies_exact_prompt(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = QueuedRoot()
    app.browser = object()
    app._chatgpt_web_running = set()
    app._chatgpt_cancel_events = {}
    app._closing = False
    app._set_chatgpt_busy = lambda busy: None
    app.mission_status = FakeLabel()
    app.refresh_missions = lambda: None
    app.refresh = lambda: None
    prompt = "the exact prepared prompt must remain available"
    notices = []
    released = []

    def fail_run(*args, **kwargs):
        raise desktop.ChatGPTSubmissionNotAttempted("ChatGPT composer selector changed before send")

    app.missions = SimpleNamespace(
        release_chatgpt_submission_attempt=lambda mission_id: released.append(mission_id) or True
    )
    monkeypatch.setattr(
        desktop, "ChatGPTWebAutomation",
        lambda browser: SimpleNamespace(run=fail_run),
    )
    monkeypatch.setattr(
        desktop.messagebox, "showwarning",
        lambda *args, **kwargs: notices.append((args, kwargs)),
    )

    app._start_chatgpt_web_execution("mission-dom-failure", prompt)

    assert app.root.callback_ready.wait(timeout=5)
    callback = app.root.callbacks.pop(0)
    callback()

    assert released == ["mission-dom-failure"]
    assert app.root.clipboard == prompt
    assert notices
    assert "هیچ متنی به ChatGPT ارسال نشده است" in notices[0][0][1]
    assert "دوباره با «شروع» اجرا کنی" in notices[0][0][1]
    assert app._chatgpt_web_running == set()


def test_chatgpt_worker_start_failure_releases_pre_submit_marker(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = SimpleNamespace(
        clipboard_clear=lambda: None,
        clipboard_append=lambda value: setattr(app.root, "clipboard", value),
        clipboard="",
    )
    app._chatgpt_web_running = set()
    app._chatgpt_cancel_events = {"mission-thread-failure": object()}
    app._set_chatgpt_busy = lambda busy: None
    app.mission_status = FakeLabel()
    prompt = "prepared prompt for safe manual fallback"
    released = []
    notices = []

    app.missions = SimpleNamespace(
        release_chatgpt_submission_attempt=lambda mission_id: released.append(mission_id) or True
    )

    class BrokenThread:
        def __init__(self, **kwargs):
            pass
        def start(self):
            raise RuntimeError("thread unavailable")

    monkeypatch.setattr(desktop.threading, "Thread", BrokenThread)
    monkeypatch.setattr(
        desktop.messagebox, "showwarning",
        lambda *args, **kwargs: notices.append(args),
    )

    app._start_chatgpt_web_execution("mission-thread-failure", prompt)

    assert released == ["mission-thread-failure"]
    assert app.root.clipboard == prompt
    assert "هیچ متنی ارسال نشد" in notices[0][1]
    assert app._chatgpt_web_running == set()
    assert app._chatgpt_cancel_events == {}


def test_ambiguous_chatgpt_submission_keeps_one_shot_marker(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = QueuedRoot()
    app.browser = object()
    app._chatgpt_web_running = set()
    app._chatgpt_cancel_events = {}
    app._closing = False
    app._set_chatgpt_busy = lambda busy: None
    app.mission_status = FakeLabel()
    app.refresh_missions = lambda: None
    app.refresh = lambda: None
    prompt = "the exact prepared prompt must remain available"
    notices = []
    released = []

    def fail_run(*args, **kwargs):
        raise desktop.ChatGPTPageUnsupported("Prompt was clicked but exact message confirmation timed out")

    app.missions = SimpleNamespace(
        release_chatgpt_submission_attempt=lambda mission_id: released.append(mission_id) or True
    )
    monkeypatch.setattr(
        desktop, "ChatGPTWebAutomation",
        lambda browser: SimpleNamespace(run=fail_run),
    )
    monkeypatch.setattr(
        desktop.messagebox, "showwarning",
        lambda *args, **kwargs: notices.append((args, kwargs)),
    )

    app._start_chatgpt_web_execution("mission-ambiguous", prompt)

    assert app.root.callback_ready.wait(timeout=5)
    callback = app.root.callbacks.pop(0)
    callback()

    assert released == []
    assert notices
    assert "پیش از هر ارسال مجدد، گفت‌وگوی ChatGPT را بررسی کن" in notices[0][0][1]
    assert app.root.clipboard == prompt


def test_start_resumes_existing_web_mission_when_auto_consent_is_enabled():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._start_running = False
    app._chatgpt_web_running = set()
    app._scope_by_label = {"محتوای کانال": "channel_content"}
    app.scope_choice = FakeVar("محتوای کانال")
    app.start_button = SimpleNamespace(configure=lambda **kwargs: None)
    app.missions = SimpleNamespace(list_runs=lambda: [{
        "id": "waiting-mission",
        "scope": "channel_content",
        "status": "waiting_for_web_response",
    }])
    app.mission_tree = SimpleNamespace(
        exists=lambda mission_id: mission_id == "waiting-mission",
        selection_set=lambda mission_id: None,
        focus=lambda mission_id: None,
    )
    app.refresh_missions = lambda: None
    app.show_mission_detail = lambda: None
    app._chatgpt_web_auto_send_enabled = lambda: True
    dispatched = []
    app._dispatch_mission = lambda mission_id: dispatched.append(mission_id) or True

    app.start_selected_mission()

    assert dispatched == ["waiting-mission"]
    assert app._start_running is False


def test_start_resumes_waiting_web_mission_in_manual_mode_too():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._start_running = False
    app._chatgpt_web_running = set()
    app._scope_by_label = {"محتوای کانال": "channel_content"}
    app.scope_choice = FakeVar("محتوای کانال")
    app.start_button = SimpleNamespace(configure=lambda **kwargs: None)
    app.missions = SimpleNamespace(list_runs=lambda: [{
        "id": "waiting-manual-mission",
        "scope": "channel_content",
        "status": "waiting_for_web_response",
    }])
    app.mission_tree = SimpleNamespace(
        exists=lambda mission_id: mission_id == "waiting-manual-mission",
        selection_set=lambda mission_id: None,
        focus=lambda mission_id: None,
    )
    app.refresh_missions = lambda: None
    app.show_mission_detail = lambda: None
    app._chatgpt_web_auto_send_enabled = lambda: False
    dispatched = []
    app._dispatch_mission = lambda mission_id: dispatched.append(mission_id) or True

    app.start_selected_mission()

    assert dispatched == ["waiting-manual-mission"]
    assert app._start_running is False


def test_chatgpt_connection_check_runs_in_background_and_reports_real_state(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._ai_connection_check_running = False
    app._closing = False
    app.ai_status = FakeLabel()
    app.root = QueuedRoot()
    app.browser = object()

    class FakeThread:
        instance = None

        def __init__(self, *, target, name, daemon):
            self.target = target
            self.name = name
            self.daemon = daemon
            FakeThread.instance = self

        def start(self):
            pass

    monkeypatch.setattr(desktop.threading, "Thread", FakeThread)
    monkeypatch.setattr(
        desktop,
        "ChatGPTWebAutomation",
        lambda browser: SimpleNamespace(
            inspect_session=lambda: {"status": "ready", "assistant_count": 0}
        ),
    )

    app.check_chatgpt_web_connection()

    assert FakeThread.instance.name == "Vitrin-ChatGPT-Connection"
    assert app._ai_connection_check_running is True
    FakeThread.instance.target()
    assert app.root.callback_ready.wait(timeout=1)
    app.root.callbacks.pop(0)()

    assert app._ai_connection_check_running is False
    assert "اتصال حساب تأیید شد" in app.ai_status.text



def test_ai_settings_exposes_firefox_profile_controls_in_a_visible_tab():
    import ast
    from pathlib import Path

    source = Path("src/vitrin_ai/desktop.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    method = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "_ai_tab"
    )
    attributes = {
        node.attr for node in ast.walk(method)
        if isinstance(node, ast.Attribute)
    }
    assert "firefox_tab" in attributes
    assert "settings_notebook" in attributes
    assert "_build_firefox_profile_controls" in attributes




def test_manual_handoff_copies_prompt_when_controlled_firefox_cannot_open(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._chatgpt_web_running = set()
    app.ai_provider_id = "chatgpt"
    app.missions = SimpleNamespace(
        get=lambda mission_id: {"id": mission_id, "scope": "channel_content"},
        has_event=lambda *args: False,
    )
    app.web_handoff = SimpleNamespace(prepare=lambda *args: "پرامپت دقیق مأموریت")
    app.mission_tree = SimpleNamespace(exists=lambda mission_id: False)
    app._confirm_chatgpt_web_auto_send_for_first_run = lambda mission_id: False
    app.browser = SimpleNamespace(last_error="نمایه Firefox در حال استفاده است.")
    app.mission_status = FakeLabel()
    copied = []
    notices = []

    class ClipboardRoot:
        def clipboard_clear(self):
            copied.clear()
        def clipboard_append(self, value):
            copied.append(value)

    app.root = ClipboardRoot()
    app.open_browser = lambda url, **kwargs: False
    monkeypatch.setattr(
        desktop.messagebox, "showwarning",
        lambda *args, **kwargs: notices.append(args),
    )

    result = app._dispatch_mission("mission-manual-fallback")

    assert result is False
    assert copied == ["پرامپت دقیق مأموریت"]
    assert notices and notices[0][0] == "مسیر دستی ChatGPT آماده است"
    assert "پرامپت مأموریت در حافظه موقت کپی شد" in notices[0][1]
    assert "Firefox باز نشد" in app.mission_status.text


def test_public_research_uses_pinned_https_without_opening_firefox(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._research_running = set()
    app.ai_provider_id = "other"
    app.mission_status = FakeLabel()
    app.browser = SimpleNamespace(
        open_public_research=lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("public research must not open Firefox")
        )
    )
    calls = []
    app.missions = SimpleNamespace(
        get=lambda mission_id: calls.append("mission-read") or {
            "id": mission_id, "scope": "channel_content"
        }
    )
    app.operations = SimpleNamespace(
        get_channel_profile=lambda: calls.append("profile-read") or {"channel_name": "ویترین"}
    )
    app.root = SimpleNamespace(after=lambda delay, callback: callback())
    app._sync_mission_activity = lambda: None
    dispatched = []
    app._dispatch_mission = lambda mission_id: dispatched.append(mission_id)
    app.execute_selected_mission_with_groq = lambda *args, **kwargs: None

    def build_queries(profile, *, scope):
        calls.append("queries-built")
        return ["query-1"]

    def collect(queries):
        calls.append(("network-worker", tuple(queries)))
        return []

    monkeypatch.setattr(desktop, "build_channel_research_queries", build_queries)
    monkeypatch.setattr(desktop, "collect_market_research_pinned", collect)
    monkeypatch.setattr(desktop, "persist_research_results", lambda *args: (0, ""))

    class ImmediateThread:
        def __init__(self, *, target, daemon, **kwargs):
            assert calls == ["mission-read", "profile-read", "queries-built"]
            self.target = target
        def start(self):
            self.target()

    monkeypatch.setattr(desktop.threading, "Thread", ImmediateThread)
    monkeypatch.setattr(desktop.messagebox, "showwarning", lambda *args, **kwargs: None)

    app._collect_public_research_before_approval("mission-pinned-research", for_groq=False)

    assert ("network-worker", ("query-1",)) in calls
    assert dispatched == ["mission-pinned-research"]
    assert app._research_running == set()
    assert "Firefox" not in app.mission_status.text

def test_chatgpt_busy_firefox_lock_releases_proven_pre_submit_reservation(monkeypatch):
    released = []
    notices = []
    busy_states = []

    class Root:
        clipboard = ""
        def after(self, delay, callback):
            callback()
        def clipboard_clear(self):
            self.clipboard = ""
        def clipboard_append(self, value):
            self.clipboard = value

    class ImmediateThread:
        def __init__(self, *, target, daemon, name=None):
            self.target = target
        def start(self):
            self.target()

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = Root()
    app._closing = False
    app._chatgpt_web_running = set()
    app._chatgpt_cancel_events = {}
    app.mission_status = FakeLabel()
    app.missions = SimpleNamespace(
        release_chatgpt_submission_attempt=lambda mission_id: released.append(mission_id) or True
    )
    app._set_chatgpt_busy = lambda value: busy_states.append(value)
    app.refresh_missions = lambda: None
    app.refresh = lambda: None
    app._run_browser_exclusive = lambda operation: (_ for _ in ()).throw(
        desktop.BrowserAutomationBusyError("Firefox is busy")
    )

    monkeypatch.setattr(desktop.threading, "Thread", ImmediateThread)
    monkeypatch.setattr(
        desktop.messagebox, "showwarning",
        lambda *args, **kwargs: notices.append(args),
    )

    app._start_chatgpt_web_execution("mission-locked", "پرامپت مأموریت")

    assert released == ["mission-locked"]
    assert app.root.clipboard == "پرامپت مأموریت"
    assert app._chatgpt_web_running == set()
    assert app._chatgpt_cancel_events == {}
    assert busy_states == [True, False]
    assert notices and notices[0][0] == "ارسال ChatGPT انجام نشد"


def test_browser_operation_lock_rejects_overlapping_sessions_without_waiting():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._browser_automation_lock = threading.Lock()
    app._browser_automation_lock.acquire()
    called = []

    try:
        with pytest.raises(RuntimeError, match="Firefox هم‌اکنون"):
            app._run_browser_exclusive(lambda: called.append("ran"))
    finally:
        app._browser_automation_lock.release()

    assert called == []


def test_browser_operation_lock_is_released_when_operation_raises():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._browser_automation_lock = threading.Lock()

    with pytest.raises(ValueError, match="test failure"):
        app._run_browser_exclusive(lambda: (_ for _ in ()).throw(ValueError("test failure")))

    assert app._browser_automation_lock.acquire(blocking=False)
    app._browser_automation_lock.release()


def test_manual_browser_open_reports_busy_state_without_touching_firefox():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._browser_automation_lock = threading.Lock()
    app._browser_automation_lock.acquire()
    calls = []
    app.browser = SimpleNamespace(
        last_error="",
        open=lambda url: calls.append(url) or True,
    )

    try:
        assert app.open_browser("https://chatgpt.com", notify=False) is False
    finally:
        app._browser_automation_lock.release()

    assert calls == []
    assert "Firefox هم‌اکنون" in app.browser.last_error
