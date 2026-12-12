from pathlib import Path
import json
import hashlib

import pytest

from vitrin_ai.missions import MissionManager, MissionError
from vitrin_ai.operations import BusinessOperations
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


def test_channel_content_accepts_brief_and_reference_asset_for_revision(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    source = tmp_path / "brand-guide.md"
    source.write_text("# راهنمای لحن\nلحن رسمی و روشن", encoding="utf-8")
    mission_id = missions.create(
        scope="channel_content",
        title="پست معرفی",
        brief="یک پست معرفی با لحن برند تهیه کن.",
        attachment_paths=[str(source)],
    )
    mission = missions.get(mission_id)
    assert mission["brief"] == "یک پست معرفی با لحن برند تهیه کن."
    assert mission["attachments"][0]["sha256"]
    store.close()




def test_create_revision_uses_real_line_breaks_in_owner_feedback(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(
        scope="channel_content",
        title="پست معرفی",
        brief="مبنای اولیه",
    )
    artifact = tmp_path / "delivery.md"
    artifact.write_text("# خروجی قبلی", encoding="utf-8")
    last_step = store.db.execute(
        "SELECT id FROM mission_steps WHERE mission_id=? ORDER BY sequence DESC LIMIT 1",
        (mission_id,),
    ).fetchone()
    store.db.execute("UPDATE mission_runs SET status='completed' WHERE id=?", (mission_id,))
    store.db.execute(
        "UPDATE mission_steps SET result=? WHERE id=?",
        (json.dumps({"artifact_path": str(artifact)}, ensure_ascii=False), last_step["id"]),
    )
    store.db.commit()

    revision_id = missions.create_revision(mission_id, "اصلاح متن و عنوان")
    revision = missions.get(revision_id)
    assert revision is not None
    assert revision["brief"] == (
        "مبنای اولیه\n\n"
        "## بازخورد مالک برای نسخه اصلاحی\n"
        "اصلاح متن و عنوان\n\n"
        "نسخه تحویل قبلی را نیز در مستندات داری؛ ایرادها را برطرف کن و خروجی کامل و اصلاح‌شده ارائه بده."
    )
    store.close()


def test_mission_attachment_is_copied_and_hashed_incrementally(tmp_path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    source = tmp_path / "brand-guide.md"
    payload = b"# Brand guide\n" + b"brand voice " * 1000
    source.write_bytes(payload)
    expected_hash = hashlib.sha256(payload).hexdigest()

    def forbidden_read_bytes(_path):
        raise AssertionError("Mission attachment hashing must not load the whole file.")

    monkeypatch.setattr(Path, "read_bytes", forbidden_read_bytes)
    store = Store(tmp_path / "vitrin.sqlite3")
    try:
        missions = MissionManager(store)
        mission_id = missions.create(scope="channel_content", attachment_paths=[str(source)])
        attachment = missions.get(mission_id)["attachments"][0]
        assert attachment["size_bytes"] == len(payload)
        assert attachment["sha256"] == expected_hash
        assert Path(attachment["stored_path"]).stat().st_size == len(payload)
    finally:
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


def test_invalid_scope_is_rejected(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    with pytest.raises(MissionError, match="حوزه"):
        missions.create(scope="made_up")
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





def test_new_channel_mission_carries_saved_channel_profile_context(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    operations = BusinessOperations(store)
    profile = {key: "" for key in operations.CHANNEL_PROFILE_FIELDS}
    profile["channel_name"] = "کانال آموزش کسب‌وکار"
    profile["audience"] = "مدیران تازه‌کار"
    profile["brand_voice"] = "شفاف، کاربردی و بدون اغراق"
    operations.save_channel_profile(profile)

    missions = MissionManager(store)
    mission_id = missions.create(
        scope="channel_content", brief=operations.channel_profile_brief()
    )
    mission = missions.get(mission_id)
    assert "کانال آموزش کسب‌وکار" in mission["brief"]
    assert "مدیران تازه‌کار" in mission["brief"]
    assert "بدون اغراق" in mission["brief"]
    store.close()



def test_mission_event_can_durably_mark_chatgpt_submission_attempt_once(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(scope="channel_content")

    other_store = Store(tmp_path / "vitrin.sqlite3")
    other_missions = MissionManager(other_store)
    event = "mission.chatgpt_web_submission_attempted"

    assert missions.has_event(mission_id, event) is False
    assert missions.claim_event(mission_id, event, "reserved before visible browser send") is True
    assert other_missions.claim_event(mission_id, event, "second process attempt") is False
    assert missions.has_event(mission_id, event) is True
    assert missions.has_event(mission_id, "mission.other_event") is False
    with pytest.raises(MissionError, match="نوع رویداد مأموریت معتبر نیست"):
        missions.claim_event(mission_id, "eitaayar.send_started")
    other_store.close()
    store.close()


def test_known_pre_submit_reservation_can_be_released_once(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(scope="channel_content")
    event = "mission.chatgpt_web_submission_attempted"
    detail = "Automatic visible ChatGPT submission attempt reserved before browser interaction."

    assert missions.claim_event(mission_id, event, detail) is True
    assert missions.release_chatgpt_submission_attempt(mission_id) is True
    assert missions.has_event(mission_id, event) is False
    assert missions.claim_event(mission_id, event, detail) is True
    assert missions.release_chatgpt_submission_attempt(mission_id) is True
    store.close()


def test_ambiguous_or_unrelated_mission_event_cannot_be_released(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(scope="channel_content")
    event = "mission.chatgpt_web_submission_attempted"

    assert missions.claim_event(mission_id, event, "send command may have reached ChatGPT") is True
    assert missions.release_chatgpt_submission_attempt(mission_id) is False
    assert missions.has_event(mission_id, event) is True
    assert missions.claim_event(mission_id, "mission.other_event", "detail") is True
    assert missions.release_chatgpt_submission_attempt(mission_id) is False
    assert missions.has_event(mission_id, "mission.other_event") is True
    store.close()

