from pathlib import Path

import pytest

from vitrin_ai.executor import ExecutionError, MissionExecutor
from vitrin_ai.missions import MissionManager
from vitrin_ai.store import Store


class FakeAI:
    def __init__(self, text=None):
        self.calls = []
        self.text = text or ("# نتیجه پروژه\n\n" + ("خروجی قابل بررسی و معیارهای تحویل. " * 30))

    def complete(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        return {"text": self.text, "model": "fake-model", "usage": {"total_tokens": 50}}


def setup_mission(tmp_path, monkeypatch, *, scope="custom_project", attachment=True):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    manager = MissionManager(store)
    source = tmp_path / "brief.md"
    source.write_text("# نیازمندی\nمعیار پذیرش روشن", encoding="utf-8")
    mission_id = manager.create(
        scope=scope,
        title="پروژه آزمایشی" if scope == "custom_project" else "",
        brief="یک خروجی قابل تحویل تولید کن." if scope == "custom_project" else "",
        attachment_paths=[str(source)] if attachment else [],
    )
    return store, manager, mission_id


def test_executor_delivers_artifact_and_records_audit(tmp_path, monkeypatch):
    store, manager, mission_id = setup_mission(tmp_path, monkeypatch)
    ai = FakeAI()
    executor = MissionExecutor(store, ai, tmp_path / "deliveries")

    result = executor.run(mission_id)

    mission = manager.get(mission_id)
    assert mission["status"] == "completed"
    artifact = Path(result["artifact_path"])
    assert artifact.is_file()
    assert "معیارهای تحویل" in artifact.read_text(encoding="utf-8")
    assert result["artifact_sha256"]
    assert ai.calls
    assert store.db.execute(
        "SELECT COUNT(*) FROM mission_events WHERE mission_id=? AND event_type='mission.delivered'",
        (mission_id,),
    ).fetchone()[0] == 1
    with pytest.raises(ExecutionError, match="تکراری"):
        executor.run(mission_id)
    store.close()


def test_executor_refuses_changed_attachment_and_marks_failed(tmp_path, monkeypatch):
    store, manager, mission_id = setup_mission(tmp_path, monkeypatch)
    mission = manager.get(mission_id)
    Path(mission["attachments"][0]["stored_path"]).write_text("tampered", encoding="utf-8")
    ai = FakeAI()
    executor = MissionExecutor(store, ai, tmp_path / "deliveries")

    with pytest.raises(ExecutionError, match="تغییر کرده"):
        executor.run(mission_id)

    assert manager.get(mission_id)["status"] == "failed"
    assert not ai.calls
    store.close()


def test_executor_rejects_unsupported_attachment_without_claiming_delivery(tmp_path, monkeypatch):
    store, manager, mission_id = setup_mission(tmp_path, monkeypatch)
    mission = manager.get(mission_id)
    original = Path(mission["attachments"][0]["stored_path"])
    unsupported = original.with_suffix(".pdf")
    original.rename(unsupported)
    store.db.execute(
        "UPDATE mission_runs SET attachments_json=replace(attachments_json, ?, ?)",
        (original.name, unsupported.name),
    )
    store.db.commit()
    ai = FakeAI()
    executor = MissionExecutor(store, ai, tmp_path / "deliveries")

    with pytest.raises(ExecutionError, match="استخراج متن آزموده"):
        executor.run(mission_id)

    assert manager.get(mission_id)["status"] == "failed"
    assert not ai.calls
    store.close()


def test_executor_rejects_short_model_output(tmp_path, monkeypatch):
    store, manager, mission_id = setup_mission(tmp_path, monkeypatch, attachment=False)
    executor = MissionExecutor(store, FakeAI("خیلی کوتاه"), tmp_path / "deliveries")
    with pytest.raises(ExecutionError, match="کافی نیست"):
        executor.run(mission_id)
    assert manager.get(mission_id)["status"] == "failed"
    store.close()
