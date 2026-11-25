from pathlib import Path
import hashlib

import pytest

from vitrin_ai.missions import MissionManager, MissionError
from vitrin_ai.store import Store


def test_owner_directed_scope_creates_persisted_mission_and_outline(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)

    mission_id = missions.create(scope="channel_content")
    mission = missions.get(mission_id)

    assert mission is not None
    assert mission["mode"] == "business"
    assert mission["status"] == "waiting_for_executor"
    assert len(mission["plan"]) >= 4
    steps = missions.list_steps()
    assert len(steps) == len(mission["plan"])
    assert all(step["mission_id"] == mission_id for step in steps)
    assert all(step["status"] == "waiting_for_executor" for step in steps)
    assert "صف محلی" in mission["blocker"]
    assert missions.list_runs()[0]["id"] == mission_id
    store.close()


def test_custom_project_requires_brief_and_keeps_attachment_hash(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    with pytest.raises(MissionError, match="فقط مأموریت‌های مرتبط"):
        missions.create(scope="custom_project")
    store.close()


def test_only_channel_content_and_related_scopes_can_be_created(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    for scope in ("business", "private_messages", "projects", "custom_project", "sales", "customer_operations"):
        with pytest.raises(MissionError, match="فقط مأموریت‌های مرتبط"):
            missions.create(scope=scope)
    for scope in ("channel_management", "channel_content", "marketing", "market_research"):
        mission_id = missions.create(scope=scope)
        assert missions.get(mission_id)["scope"] == scope
    store.close()


def test_project_creation_is_rejected_even_with_brief_and_attachment(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    source = tmp_path / "requirements.txt"
    source.write_text("پیوست پروژه", encoding="utf-8")
    with pytest.raises(MissionError, match="فقط مأموریت‌های مرتبط"):
        missions.create(scope="custom_project", title="پروژه", brief="شرح پروژه", attachment_paths=[str(source)])
    store.close()
    source.write_text("هدف پروژه و معیار تحویل", encoding="utf-8")
    mission_id = missions.create(
        scope="custom_project",
        title="تحویل پروژه",
        brief="یک نرم‌افزار کامل بساز و مستندات و آزمون‌ها را تحویل بده.",
        attachment_paths=[str(source)],
    )
    mission = missions.get(mission_id)
    attachment = mission["attachments"][0]
    stored = Path(attachment["stored_path"])
    assert stored.is_file()
    assert stored.read_text(encoding="utf-8") == source.read_text(encoding="utf-8")
    assert attachment["sha256"] == hashlib.sha256(stored.read_bytes()).hexdigest()
    assert len(mission["plan"]) >= 5
    assert len([s for s in missions.list_steps() if s["mission_id"] == mission_id]) == len(mission["plan"])
    assert mission["status"] == "waiting_for_executor"
    store.close()


def test_invalid_scope_and_non_project_attachments_are_rejected(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    with pytest.raises(MissionError, match="حوزه"):
        missions.create(scope="made_up")
    source = tmp_path / "brief.md"
    source.write_text("brief", encoding="utf-8")
    with pytest.raises(MissionError, match="فقط در حالت پروژه"):
        missions.create(scope="business", attachment_paths=[str(source)])
    store.close()



@pytest.mark.parametrize(
    "scope",
    ["marketing", "market_research"],
)
def test_additional_business_domains_are_independently_startable(
    scope: str, tmp_path: Path, monkeypatch
):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / f"{scope}.sqlite3")
    missions = MissionManager(store)

    mission_id = missions.create(scope=scope)
    mission = missions.get(mission_id)

    assert mission is not None
    assert mission["scope"] == scope
    assert mission["mode"] == "business"
    assert mission["status"] == "waiting_for_executor"
    assert len(mission["plan"]) >= 4
    store.close()


