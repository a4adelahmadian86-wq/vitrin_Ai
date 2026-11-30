"""Regression coverage for the real Tk desktop startup path."""

import os
import tkinter as tk

import pytest


@pytest.mark.skipif(os.name != "nt", reason="The packaged desktop startup smoke test runs on Windows CI.")
def test_desktop_constructs_and_refreshes_before_showing_window(tmp_path, monkeypatch):
    from vitrin_ai import desktop

    monkeypatch.setattr(desktop, "app_data_dir", lambda: tmp_path)
    root = tk.Tk()
    root.withdraw()
    app = None
    try:
        app = desktop.VitrinApp(root)
        root.update_idletasks()

        # This counter is updated by the initial refresh() in VitrinApp.__init__.
        assert app.task_count.cget("text").endswith("فعالیت")
        assert app.task_tree.winfo_exists()
        assert app.start_button.winfo_exists()
        assert app.home_shell.winfo_exists()
        assert app.home_shell.winfo_manager() == "pack"
        # Channel startup must not import or require legacy business-market evidence.
        assert not hasattr(app, "w02_imported_count")
        assert not hasattr(app, "w02_import_error")
        # Legacy project, business-operation, workflow and connection workspaces
        # must not be reachable through the owner-facing navigation.
        for hidden_frame in (
            app.tasks, app.connections, app.workflow_tab, app.operations_tab,
        ):
            assert hidden_frame.winfo_manager() == ""
        assert app.home_canvas.winfo_exists()
        assert app.home_scrollbar.winfo_exists()
        assert app.home_channel_connection_status.winfo_exists()
        assert callable(app.open_content_library)
        assert callable(app.open_channel_profile)
        assert callable(app.open_public_channel_overview)
        assert callable(app.open_public_channel_overview)
        assert callable(app._save_delivery_to_content_library)
        assert not hasattr(app, "approval_tree")
        assert not hasattr(app, "eitaa_inbox")
        assert app.scope_combo.winfo_exists()
        assert app.scope_choice.get() == desktop.MISSION_SCOPES["channel_management"]
        assert app._scope_by_label[app.scope_choice.get()] == "channel_management"
        assert set(app._scope_by_label.values()) == {
            "channel_management", "channel_content", "marketing", "market_research"
        }
    finally:
        if app is not None:
            app.store.close()
        root.destroy()


@pytest.mark.skipif(os.name != "nt", reason="The hidden Tk entrypoint smoke test is Windows-only.")
def test_desktop_main_smoke_test_mode_constructs_and_closes_cleanly(tmp_path, monkeypatch):
    import sys
    from vitrin_ai import desktop

    monkeypatch.setattr(desktop, "app_data_dir", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["Vitrin.exe", "--smoke-test"])
    desktop.main()


def test_content_library_import_uses_only_the_final_verified_stage(tmp_path):
    import hashlib
    import json
    from vitrin_ai.desktop import VitrinApp

    class FakeMissions:
        def get(self, _mission_id):
            return {"scope": "channel_content", "title": "چرخه کانال", "brief": ""}

        def list_research_sources(self, _mission_id):
            return []

        def list_research_pages(self, _mission_id):
            return []

    class FakeOperations:
        def __init__(self):
            self.created = None

        def create_content_draft(self, **kwargs):
            self.created = kwargs
            return "draft-final"

    app = object.__new__(VitrinApp)
    app.missions = FakeMissions()
    app.operations = FakeOperations()

    old_block = """[[VITRIN_SELECTED_TOPIC_DRAFT]]
{"selected_topic":"قدیمی","title":"پست قدیمی","body":"پست قدیمی","cta":"","hashtags":[],"source_urls":[]}
[[/VITRIN_SELECTED_TOPIC_DRAFT]]"""
    final_block = """[[VITRIN_SELECTED_TOPIC_DRAFT]]
{"selected_topic":"موضوع نهایی","title":"پست نهایی","body":"پست نهایی\\nمتن نهایی","cta":"اقدام کن","hashtags":["#کانال"],"source_urls":[]}
[[/VITRIN_SELECTED_TOPIC_DRAFT]]"""
    report = tmp_path / "delivery.md"
    report.write_text(old_block, encoding="utf-8")
    final_stage = tmp_path / "final-stage.md"
    final_stage.write_text(final_block, encoding="utf-8")
    result = {
        "artifact_path": str(report),
        "artifact_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
        "stages": [{
            "artifact_path": str(final_stage),
            "artifact_sha256": hashlib.sha256(final_stage.read_bytes()).hexdigest(),
        }],
    }

    assert app._save_delivery_to_content_library("mission-1", result) == "draft-final"
    assert app.operations.created["title"] == "پست نهایی"
    assert app.operations.created["body"].startswith("پست نهایی\nمتن نهایی")
    assert "#کانال" in app.operations.created["body"]
    assert app.operations.created["channel"] == "eitaa"


def test_content_library_import_rejects_sources_not_in_captured_evidence(tmp_path):
    import hashlib
    from vitrin_ai.desktop import VitrinApp
    from vitrin_ai.operations import OperationsError

    class FakeMissions:
        def get(self, _mission_id):
            return {"scope": "channel_content", "title": "چرخه کانال", "brief": ""}

        def list_research_sources(self, _mission_id):
            return []

        def list_research_pages(self, _mission_id):
            return []

    class FakeOperations:
        created = None

        def create_content_draft(self, **kwargs):
            self.created = kwargs
            return "draft-unsafe"

    app = object.__new__(VitrinApp)
    app.missions = FakeMissions()
    app.operations = FakeOperations()
    final_stage = tmp_path / "final-stage.md"
    final_stage.write_text(
        """[[VITRIN_SELECTED_TOPIC_DRAFT]]
{"selected_topic":"موضوع","title":"پست","body":"پست","cta":"","hashtags":[],"source_urls":["https://not-captured.example/source"]}
[[/VITRIN_SELECTED_TOPIC_DRAFT]]""",
        encoding="utf-8",
    )
    report = tmp_path / "delivery.md"
    report.write_text("گزارش", encoding="utf-8")
    result = {
        "artifact_path": str(report),
        "artifact_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
        "stages": [{
            "artifact_path": str(final_stage),
            "artifact_sha256": hashlib.sha256(final_stage.read_bytes()).hexdigest(),
        }],
    }
    with pytest.raises(OperationsError, match="منبعی ارجاع داده"):
        app._save_delivery_to_content_library("mission-1", result)
    assert app.operations.created is None


def test_open_local_media_verifies_exact_approved_hash_before_launch(tmp_path, monkeypatch):
    import hashlib
    from vitrin_ai import desktop
    from vitrin_ai.desktop import VitrinApp

    app = object.__new__(VitrinApp)
    app.root = None
    media = tmp_path / "approved.png"
    media.write_bytes(b"approved-image")
    launched = []
    errors = []
    monkeypatch.setattr(desktop.os, "startfile", lambda path: launched.append(path), raising=False)
    monkeypatch.setattr(desktop.messagebox, "showerror", lambda *args, **kwargs: errors.append(args))
    digest = hashlib.sha256(b"approved-image").hexdigest()

    assert app._open_local_file(
        media, expected_sha256=digest, expected_size=len(b"approved-image")
    )
    assert launched == [str(media.resolve())]
    assert not app._open_local_file(media, expected_sha256="0" * 64)
    assert len(launched) == 1
    assert errors


def test_channel_approval_is_bound_to_exact_qa_reviewed_content_snapshot():
    from vitrin_ai.desktop import VitrinApp
    from vitrin_ai.eitaayar import EitaaYarError

    content_id = "draft-123"
    digest = "a" * 64
    snapshot = {
        "sha256": digest,
        "draft": {"id": content_id, "body": "متن تأییدشده", "qa_status": "passed"},
        "assets": [],
    }

    class FakeCursor:
        def fetchone(self):
            return {"detail": f"{content_id}:{digest}"}

    class FakeDB:
        def execute(self, query, params):
            assert params == ("approval-1",)
            assert "eitaayar.content_approval_linked" in query
            return FakeCursor()

    class FakeStore:
        db = FakeDB()

    class FakeOperations:
        def content_publication_snapshot(self, selected_id):
            assert selected_id == content_id
            return snapshot

    app = object.__new__(VitrinApp)
    app.store = FakeStore()
    app.operations = FakeOperations()
    assert app._approved_content_snapshot_for_publication("approval-1") is snapshot


def test_channel_approval_rejects_changed_or_non_qa_content_snapshot():
    from vitrin_ai.desktop import VitrinApp
    from vitrin_ai.eitaayar import EitaaYarError

    content_id = "draft-456"
    digest = "b" * 64

    class FakeCursor:
        def fetchone(self):
            return {"detail": f"{content_id}:{digest}"}

    class FakeDB:
        def execute(self, query, params):
            return FakeCursor()

    class FakeStore:
        db = FakeDB()

    class FakeOperations:
        snapshot = {
            "sha256": "c" * 64,
            "draft": {"id": content_id, "body": "متن تغییرکرده", "qa_status": "passed"},
            "assets": [],
        }

        def content_publication_snapshot(self, selected_id):
            return self.snapshot

    app = object.__new__(VitrinApp)
    app.store = FakeStore()
    app.operations = FakeOperations()
    with pytest.raises(EitaaYarError, match="پس از درخواست تأیید تغییر کرده‌اند"):
        app._approved_content_snapshot_for_publication("approval-2")

    app.operations.snapshot = {
        "sha256": digest,
        "draft": {"id": content_id, "body": "متن", "qa_status": "needs_review"},
        "assets": [],
    }
    with pytest.raises(EitaaYarError, match="وضعیت QA"):
        app._approved_content_snapshot_for_publication("approval-2")


def test_channel_approval_without_content_link_fails_closed():
    from vitrin_ai.desktop import VitrinApp
    from vitrin_ai.eitaayar import EitaaYarError

    class FakeCursor:
        def fetchone(self):
            return None

    class FakeDB:
        def execute(self, query, params):
            return FakeCursor()

    class FakeStore:
        db = FakeDB()

    app = object.__new__(VitrinApp)
    app.store = FakeStore()
    with pytest.raises(EitaaYarError, match="به نسخه مشخصی"):
        app._approved_content_snapshot_for_publication("legacy-approval")
