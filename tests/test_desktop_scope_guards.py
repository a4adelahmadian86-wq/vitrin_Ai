from types import SimpleNamespace

from vitrin_ai import desktop


def test_legacy_non_channel_mission_cannot_run_with_groq(monkeypatch):
    warnings = []
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = None
    app.mission_tree = SimpleNamespace(selection=lambda: [])
    app.missions = SimpleNamespace(get=lambda mission_id: {
        "id": mission_id,
        "scope": "private_messages",
        "status": "waiting_for_executor",
    })
    app._api_mission_running = set()
    monkeypatch.setattr(
        desktop.messagebox, "showwarning",
        lambda *args, **kwargs: warnings.append(args[0]),
    )

    app.execute_selected_mission_with_groq("legacy-private-mission")

    assert warnings == ["خارج از دامنه ویترین"]
    assert app._api_mission_running == set()


def test_legacy_non_channel_mission_cannot_be_dispatched_to_web_ai(monkeypatch):
    warnings = []
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = None
    app.missions = SimpleNamespace(get=lambda mission_id: {
        "id": mission_id,
        "scope": "custom_project",
        "status": "waiting_for_executor",
    })
    monkeypatch.setattr(
        desktop.messagebox, "showwarning",
        lambda *args, **kwargs: warnings.append(args[0]),
    )

    assert app._dispatch_mission("legacy-project-mission") is False
    assert warnings == ["خارج از دامنه ویترین"]
