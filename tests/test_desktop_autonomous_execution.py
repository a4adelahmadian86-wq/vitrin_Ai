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
