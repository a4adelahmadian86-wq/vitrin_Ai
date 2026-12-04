from __future__ import annotations

import hashlib
from types import SimpleNamespace

from vitrin_ai import desktop


def test_groq_internal_content_execution_does_not_open_second_approval_dialog(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    manifest = "approved-provider-consent-manifest"
    executed = {}

    class ImmediateThread:
        def __init__(self, *, target, daemon):
            self.target = target
            self.daemon = daemon

        def start(self):
            self.target()

    class Status:
        def configure(self, **kwargs):
            pass

    class Root:
        def after(self, delay, callback):
            callback()

    class Executor:
        def build_approval_manifest(self, mission_id):
            return manifest

        def execute(self, mission_id, *, approved_scope_sha256, progress_callback):
            executed["mission_id"] = mission_id
            executed["digest"] = approved_scope_sha256
            progress_callback(1, 1, "تولید محتوا", "completed")
            return {
                "stage_count": 1,
                "artifact_path": "draft.md",
                "model": "test-model",
                "artifact_sha256": "abc123",
            }

    app.mission_tree = SimpleNamespace(selection=lambda: [])
    app.missions = SimpleNamespace(get=lambda mission_id: {
        "id": mission_id, "status": "waiting_for_executor", "scope": "channel_content"
    })
    app._api_mission_running = set()
    app.mission_executor = Executor()
    app.mission_status = Status()
    app.root = Root()
    app.refresh_missions = lambda: None
    app.refresh = lambda: None
    app._save_delivery_to_content_library = lambda mission_id, result: "draft-1"

    monkeypatch.setattr(desktop.threading, "Thread", ImmediateThread)
    monkeypatch.setattr(
        desktop.tk, "Toplevel",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("unexpected approval dialog")),
    )
    monkeypatch.setattr(desktop.messagebox, "showinfo", lambda *args, **kwargs: None)

    app.execute_selected_mission_with_groq("mission-1", _research_ready=True)

    assert executed == {
        "mission_id": "mission-1",
        "digest": hashlib.sha256(manifest.encode("utf-8")).hexdigest(),
    }
    assert app._api_mission_running == set()


def test_create_mission_status_uses_channel_content_language():
    messages = []
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.missions = SimpleNamespace(create=lambda **kwargs: "mission-1")
    app.refresh_missions = lambda: None
    app.refresh = lambda: None
    app._dispatch_mission = lambda mission_id: True
    app.mission_status = SimpleNamespace(
        configure=lambda **kwargs: messages.append(kwargs["text"])
    )

    assert app._create_mission("channel_content", title="پست تازه") == "mission-1"
    assert messages == [
        "پرامپت مأموریت محتوایی برای سرویس وب آماده شد؛ پاسخ را پس از اجرا در ویترین ثبت کن."
    ]
    assert "پروژه" not in messages[0]


def test_start_content_cycle_uses_saved_public_username_for_read_only_snapshot():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._public_channel_read_running = False
    app._api_mission_running = set()
    app._research_running = set()
    app.missions = SimpleNamespace(list_runs=lambda: [])
    app.operations = SimpleNamespace(
        get_channel_profile=lambda: {"public_channel_username": "vitrin_Ai"}
    )
    calls = []
    app.open_public_channel_overview = lambda *, auto_start: calls.append(auto_start)

    app.start_content_cycle()

    assert calls == [True]


def test_start_content_cycle_without_public_username_continues_without_snapshot():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._public_channel_read_running = False
    app._api_mission_running = set()
    app._research_running = set()
    app.missions = SimpleNamespace(list_runs=lambda: [])
    app.operations = SimpleNamespace(
        get_channel_profile=lambda: {"public_channel_username": ""}
    )
    status_messages = []
    app.home_channel_connection_status = SimpleNamespace(
        configure=lambda **kwargs: status_messages.append(kwargs["text"])
    )
    snapshots = []
    app._create_channel_topic_mission_from_snapshot = lambda snapshot: snapshots.append(snapshot)

    app.start_content_cycle()

    assert snapshots == [None]
    assert status_messages == [
        "شناسه عمومی ثبت نشده؛ چرخه محتوا بر اساس مشخصات کانال و تحقیق عمومی شروع می‌شود."
    ]


def test_start_content_cycle_reuses_active_mission_instead_of_creating_duplicate():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._public_channel_read_running = False
    app._api_mission_running = set()
    app._research_running = set()
    app.missions = SimpleNamespace(list_runs=lambda: [{
        "id": "existing-mission",
        "scope": "channel_content",
        "status": "waiting_for_web_response",
    }])
    selected = []
    app.mission_tree = SimpleNamespace(
        exists=lambda mission_id: mission_id == "existing-mission",
        selection_set=lambda mission_id: selected.append(("select", mission_id)),
        focus=lambda mission_id: selected.append(("focus", mission_id)),
    )
    app.refresh_missions = lambda: selected.append(("refresh", None))
    app.show_mission_detail = lambda: selected.append(("detail", None))
    app.mission_status = SimpleNamespace(
        configure=lambda **kwargs: selected.append(("status", kwargs["text"]))
    )
    app.open_public_channel_overview = lambda **kwargs: selected.append(("unexpected-read", kwargs))
    app._create_channel_topic_mission_from_snapshot = lambda snapshot: selected.append(("unexpected-create", snapshot))

    app.start_content_cycle()

    assert selected == [
        ("refresh", None),
        ("select", "existing-mission"),
        ("focus", "existing-mission"),
        ("detail", None),
        ("status", "یک مأموریت محتوایی هنوز ناتمام است؛ همان مأموریت انتخاب شد و چرخه تازه‌ای ساخته نشد."),
    ]


def test_content_cycle_snapshot_creates_channel_mission_and_hands_off_to_public_research():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    created = {}
    events = []

    class Value:
        def set(self, value):
            events.append(("scope", value))

    app.missions = SimpleNamespace(
        list_runs=lambda: [],
        create=lambda **kwargs: (created.update(kwargs) or "mission-content-cycle"),
    )
    app.operations = SimpleNamespace(
        get_channel_profile=lambda: {
            "channel_name": "ویترین خلاق",
            "content_pillars": "هوش مصنوعی، آموزش کاربردی",
        },
        channel_profile_brief=lambda: "پروفایل تأییدشده کانال",
    )
    app._scope_by_label = {"مدیریت کانال": "channel_management"}
    app.scope_choice = Value()
    app.refresh_missions = lambda: events.append(("refresh_missions", None))
    app.refresh = lambda: events.append(("refresh", None))
    app.mission_tree = SimpleNamespace(
        exists=lambda mission_id: mission_id == "mission-content-cycle",
        selection_set=lambda mission_id: events.append(("select", mission_id)),
        focus=lambda mission_id: events.append(("focus", mission_id)),
    )
    app.show_mission_detail = lambda: events.append(("detail", None))
    app.mission_status = SimpleNamespace(
        configure=lambda **kwargs: events.append(("status", kwargs["text"]))
    )
    app.groq_ai = SimpleNamespace(is_ready=lambda: False)
    app._collect_public_research_before_approval = (
        lambda mission_id, *, for_groq: events.append(("research", mission_id, for_groq))
    )

    snapshot = SimpleNamespace(posts=(), pages_read=2, more_available=True)
    mission_id = app._create_channel_topic_mission_from_snapshot(snapshot)

    assert mission_id == "mission-content-cycle"
    assert created["scope"] == "channel_management"
    assert created["title"] == "تحلیل عملکرد و انتخاب موضوعات بعدی"
    assert "پروفایل تأییدشده کانال" in created["brief"]
    assert '"pages_read": 2' in created["brief"]
    assert '"more_available": true' in created["brief"]
    assert ("research", "mission-content-cycle", False) in events
    assert ("scope", "مدیریت کانال") in events
