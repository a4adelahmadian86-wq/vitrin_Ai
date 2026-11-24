import hashlib
from pathlib import Path

import pytest

from vitrin_ai.mission_executor import GroqMissionExecutor, MissionExecutionError
from vitrin_ai.missions import MissionManager
from vitrin_ai.store import Store


class FakeProvider:
    def __init__(self, *, ready=True):
        self.ready = ready
        self.calls = []

    def is_ready(self):
        return self.ready

    def complete(self, **kwargs):
        self.calls.append(kwargs)
        return {
            "model": "openai/gpt-oss-120b",
            "content": "# نتیجه\n\nاین یک خروجی آزمایشی است.",
            "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
        }


def make_mission(tmp_path, monkeypatch, *, attachments=()):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(
        scope="custom_project" if attachments else "market_research",
        title="بررسی بازار",
        brief="فقط اطلاعات عمومی بازار را تحلیل کن." if attachments else "",
        attachment_paths=list(attachments),
    )
    return store, missions, mission_id



def test_groq_execution_rejects_missing_or_changed_payload_approval(tmp_path, monkeypatch):
    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    provider = FakeProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")

    with pytest.raises(MissionExecutionError, match="هش"):
        executor.execute(mission_id)

    reviewed = executor.build_prompt(mission_id)
    digest = hashlib.sha256(reviewed.encode("utf-8")).hexdigest()
    missions.db.execute("UPDATE mission_runs SET title=? WHERE id=?", ("عنوان تغییر یافته", mission_id))
    missions.db.commit()
    with pytest.raises(MissionExecutionError, match="تغییر کرده"):
        executor.execute(mission_id, approved_payload_sha256=digest)

    assert provider.calls == []
    store.close()


def test_mission_requires_exact_payload_approval(tmp_path, monkeypatch):
    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    provider = FakeProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")

    with pytest.raises(MissionExecutionError, match="هشِ متن کامل"):
        executor.execute(mission_id)

    assert provider.calls == []
    assert missions.get(mission_id)["status"] == "waiting_for_executor"
    store.close()


def test_public_mission_executes_and_persists_audited_delivery(tmp_path, monkeypatch):
    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    provider = FakeProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")

    result = executor.execute(mission_id, approved_payload_sha256=hashlib.sha256(executor.build_prompt(mission_id).encode("utf-8")).hexdigest())

    artifact = Path(result["artifact_path"])
    assert artifact.is_file()
    assert "AI-generated; claims and external sources require owner review" in artifact.read_text(encoding="utf-8")
    assert result["artifact_sha256"]
    assert provider.calls[0]["task_type"] == "research"
    assert provider.calls[0]["data_class"] == "public"
    mission = missions.get(mission_id)
    assert mission["status"] == "completed"
    events = store.db.execute(
        "SELECT event_type FROM mission_events WHERE mission_id=?", (mission_id,)
    ).fetchall()
    assert any(row["event_type"] == "mission.groq_api_delivered" for row in events)
    assert missions.list_steps()[-1]["status"] == "completed"
    store.close()


def test_local_attachments_are_never_sent_to_groq(tmp_path, monkeypatch):
    source = tmp_path / "private-brief.txt"
    source.write_text("customer confidential data", encoding="utf-8")
    store, missions, mission_id = make_mission(tmp_path, monkeypatch, attachments=[source])
    provider = FakeProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")

    with pytest.raises(MissionExecutionError, match="پیوست محلی"):
        executor.execute(mission_id, approved_payload_sha256=hashlib.sha256(executor.build_prompt(mission_id).encode("utf-8")).hexdigest())

    assert provider.calls == []
    assert missions.get(mission_id)["status"] == "waiting_for_executor"
    store.close()


def test_unready_provider_keeps_mission_queued(tmp_path, monkeypatch):
    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    executor = GroqMissionExecutor(missions, FakeProvider(ready=False), tmp_path / "deliveries")

    with pytest.raises(MissionExecutionError, match="آماده نیست"):
        executor.execute(mission_id, approved_payload_sha256=hashlib.sha256(executor.build_prompt(mission_id).encode("utf-8")).hexdigest())

    assert missions.get(mission_id)["status"] == "waiting_for_executor"
    store.close()


def test_completed_mission_cannot_be_executed_twice(tmp_path, monkeypatch):
    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    provider = FakeProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")

    executor.execute(mission_id, approved_payload_sha256=hashlib.sha256(executor.build_prompt(mission_id).encode("utf-8")).hexdigest())
    with pytest.raises(MissionExecutionError, match="وضعیت آماده"):
        executor.execute(mission_id, approved_payload_sha256=hashlib.sha256(executor.build_prompt(mission_id).encode("utf-8")).hexdigest())

    assert len(provider.calls) == 1
    store.close()
