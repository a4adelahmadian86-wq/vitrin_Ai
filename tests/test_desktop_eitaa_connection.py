"""Regression tests for the owner-visible Firefox connection workflow."""

from types import SimpleNamespace

from vitrin_ai import desktop


class FakeLabel:
    def __init__(self):
        self.text = ""

    def configure(self, **kwargs):
        self.text = kwargs.get("text", self.text)


class FakeButton:
    def __init__(self):
        self.state = "normal"

    def configure(self, **kwargs):
        self.state = kwargs.get("state", self.state)


class FakeRoot:
    def after(self, delay, callback):
        callback()


class FakeThread:
    instances = []

    def __init__(self, *, target, args, name, daemon):
        self.target = target
        self.args = args
        self.name = name
        self.daemon = daemon
        self.started = False
        self.instances.append(self)

    def start(self):
        self.started = True


def make_app():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = FakeRoot()
    app._browser_open_calls = []
    app.browser = SimpleNamespace(
        open_eitaa_automation=lambda: app._browser_open_calls.append("open") or True,
        last_error="",
    )
    app.home_channel_connection_status = FakeLabel()
    app._eitaa_connecting = False
    app._eitaa_connect_generation = 0
    app._eitaa_connect_buttons = [FakeButton(), FakeButton()]
    app._closing = False
    return app


def test_home_page_exposes_controlled_firefox_connect_and_verify_actions():
    import inspect

    source = inspect.getsource(desktop.VitrinApp._home_tab)
    assert "command=self.start_eitaa_automation" in source
    assert "command=self.verify_eitaa_channel_connection" in source
    assert "command=self.open_public_channel_overview" in source


def test_start_eitaa_automation_runs_connection_work_off_the_ui_thread(monkeypatch):
    FakeThread.instances.clear()
    monkeypatch.setattr(desktop.threading, "Thread", FakeThread)
    app = make_app()

    app.start_eitaa_automation()

    assert FakeThread.instances[0].started is True
    assert FakeThread.instances[0].name == "Vitrin-Eitaa-Connection"
    assert app._browser_open_calls == []
    assert app._eitaa_connecting is True
    assert all(button.state == "disabled" for button in app._eitaa_connect_buttons)
    assert "در حال آماده‌سازی" in app.home_channel_connection_status.text


def test_connection_worker_opens_controlled_browser_verifies_and_restores_controls(monkeypatch):
    calls = []

    class FakeClient:
        def __init__(self, timeout):
            calls.append(("client", timeout))

        def connect(self):
            calls.append(("connect",))

        def start_session(self):
            calls.append(("session",))

        def end_session(self):
            calls.append(("end",))

    snapshot = {
        "login_required": False,
        "channel_verified": True,
        "channel_title": "ویترین خلاق",
        "chat_header_visible": True,
        "app_shell_visible": True,
    }
    monkeypatch.setattr(desktop, "MarionetteClient", FakeClient)
    monkeypatch.setattr(desktop, "inspect_eitaa_channel_page", lambda client: calls.append(("inspect",)) or snapshot)
    monkeypatch.setattr(desktop.time, "sleep", lambda seconds: None)
    app = make_app()
    app._eitaa_connecting = True
    app._eitaa_connect_generation = 1
    for button in app._eitaa_connect_buttons:
        button.configure(state="disabled")

    app._eitaa_connection_worker(1, True)

    assert calls[0][0] == "client"
    assert ("connect",) in calls
    assert ("session",) in calls
    assert ("inspect",) in calls
    assert ("end",) in calls
    assert app._browser_open_calls == ["open"]
    assert app._eitaa_connecting is False
    assert all(button.state == "normal" for button in app._eitaa_connect_buttons)
    assert "ویترین خلاق" in app.home_channel_connection_status.text


def test_manual_verify_does_not_launch_a_second_firefox(monkeypatch):
    FakeThread.instances.clear()
    monkeypatch.setattr(desktop.threading, "Thread", FakeThread)
    app = make_app()
    app.verify_eitaa_channel_connection()

    assert FakeThread.instances[0].args == (1, False)
    assert app._eitaa_connecting is True
    assert "بررسی نشست واقعی Firefox" in app.home_channel_connection_status.text



def test_one_click_start_continues_from_public_snapshot_without_intermediate_window(monkeypatch):
    snapshot = SimpleNamespace(username="vitrin_Ai", posts=[object()])
    created = []
    shown = []

    class Reader:
        def fetch(self, username):
            assert username == "vitrin_Ai"
            return snapshot

    class ImmediateThread:
        def __init__(self, *, target, daemon, name=None):
            self.target = target
        def start(self):
            self.target()

    app = make_app()
    app.operations = SimpleNamespace(
        get_channel_profile=lambda: {"public_channel_username": "vitrin_Ai"}
    )
    app._public_channel_read_running = False
    app._sync_mission_activity = lambda: None
    app._create_channel_topic_mission_from_snapshot = lambda value: created.append(value)
    app._show_public_channel_snapshot = lambda value: shown.append(value)

    monkeypatch.setattr(desktop, "PublicEitaaChannelReader", Reader)
    monkeypatch.setattr(desktop.threading, "Thread", ImmediateThread)

    app.open_public_channel_overview(auto_start=True)

    assert created == [snapshot]
    assert shown == []
    assert app._public_channel_read_running is False
    assert "پست قابل مشاهده دریافت شد" in app.home_channel_connection_status.text
