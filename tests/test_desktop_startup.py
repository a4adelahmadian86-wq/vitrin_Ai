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
        assert app.settings_notebook.winfo_exists()
        assert app.settings_notebook.index("end") == 2
        app.show_eitaayar_settings()
        assert app.settings_notebook.index(app.settings_notebook.select()) == 1
        app.show_ai_settings()
        assert app.settings_notebook.index(app.settings_notebook.select()) == 0
        assert app._scope_by_label[app.scope_choice.get()] == "channel_management"
        assert set(app._scope_by_label.values()) == {
            "channel_management", "channel_content", "marketing", "market_research"
        }
    finally:
        if app is not None:
            app.store.close()
        root.destroy()
