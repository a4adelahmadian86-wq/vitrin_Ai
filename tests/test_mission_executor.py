import hashlib
from pathlib import Path

import pytest

from vitrin_ai.mission_executor import GroqMissionExecutor, MissionExecutionError
from vitrin_ai.missions import MissionManager
from vitrin_ai.store import Store
from vitrin_ai.research import SearchResult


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

    reviewed = executor.build_approval_manifest(mission_id)
    digest = hashlib.sha256(reviewed.encode("utf-8")).hexdigest()
    missions.db.execute("UPDATE mission_runs SET title=? WHERE id=?", ("عنوان تغییر یافته", mission_id))
    missions.db.commit()
    with pytest.raises(MissionExecutionError, match="تغییر کرده"):
        executor.execute(mission_id, approved_scope_sha256=digest)

    assert provider.calls == []
    store.close()


def test_mission_requires_exact_payload_approval(tmp_path, monkeypatch):
    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    provider = FakeProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")

    with pytest.raises(MissionExecutionError, match="دامنه کامل"):
        executor.execute(mission_id)

    assert provider.calls == []
    assert missions.get(mission_id)["status"] == "waiting_for_executor"
    store.close()


def test_public_mission_executes_and_persists_audited_delivery(tmp_path, monkeypatch):
    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    provider = FakeProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")

    result = executor.execute(mission_id, approved_scope_sha256=hashlib.sha256(executor.build_approval_manifest(mission_id).encode("utf-8")).hexdigest())

    artifact = Path(result["artifact_path"])
    assert artifact.is_file()
    assert "خروجی AI؛ شواهد مستقل محسوب نمی‌شود" in artifact.read_text(encoding="utf-8")
    assert result["artifact_sha256"]
    assert len(provider.calls) == len(missions.get(mission_id)["plan"])
    assert provider.calls[0]["task_type"] == "research"
    assert provider.calls[0]["data_class"] == "public"
    assert provider.calls[0]["max_tokens"] == 1800
    assert "خروجی مراحل قبلی" in provider.calls[1]["prompt"]
    assert "این یک خروجی آزمایشی است" in provider.calls[1]["prompt"]
    assert result["stage_count"] == len(missions.get(mission_id)["plan"])
    assert len(result["stages"]) == result["stage_count"]
    assert result["stages"][0]["quality_gate"]["owner_review_required"] is True
    assert result["stages"][0]["quality_gate"]["independent_fact_check"] is False
    assert all(step["status"] == "completed" for step in missions.list_steps())
    mission = missions.get(mission_id)
    assert mission["status"] == "completed"
    events = store.db.execute(
        "SELECT event_type FROM mission_events WHERE mission_id=?", (mission_id,)
    ).fetchall()
    assert any(row["event_type"] == "mission.groq_multistage_delivered" for row in events)
    assert missions.list_steps()[-1]["status"] == "completed"
    store.close()


def test_local_attachments_are_never_sent_to_groq(tmp_path, monkeypatch):
    source = tmp_path / "private-brief.txt"
    source.write_text("customer confidential data", encoding="utf-8")
    store, missions, mission_id = make_mission(tmp_path, monkeypatch, attachments=[source])
    provider = FakeProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")

    with pytest.raises(MissionExecutionError, match="پیوست محلی"):
        executor.execute(mission_id, approved_scope_sha256=hashlib.sha256(executor.build_approval_manifest(mission_id).encode("utf-8")).hexdigest())

    assert provider.calls == []
    assert missions.get(mission_id)["status"] == "waiting_for_executor"
    store.close()


def test_unready_provider_keeps_mission_queued(tmp_path, monkeypatch):
    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    executor = GroqMissionExecutor(missions, FakeProvider(ready=False), tmp_path / "deliveries")

    with pytest.raises(MissionExecutionError, match="آماده نیست"):
        executor.execute(mission_id, approved_scope_sha256=hashlib.sha256(executor.build_approval_manifest(mission_id).encode("utf-8")).hexdigest())

    assert missions.get(mission_id)["status"] == "waiting_for_executor"
    store.close()


def test_completed_mission_cannot_be_executed_twice(tmp_path, monkeypatch):
    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    provider = FakeProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")

    executor.execute(mission_id, approved_scope_sha256=hashlib.sha256(executor.build_approval_manifest(mission_id).encode("utf-8")).hexdigest())
    with pytest.raises(MissionExecutionError, match="وضعیت آماده"):
        executor.execute(mission_id, approved_scope_sha256=hashlib.sha256(executor.build_approval_manifest(mission_id).encode("utf-8")).hexdigest())

    assert len(provider.calls) == len(missions.get(mission_id)["plan"])
    store.close()



def test_failed_stage_is_resumable_and_completed_stages_are_not_repeated(tmp_path, monkeypatch):
    class FailsOnceProvider(FakeProvider):
        def __init__(self):
            super().__init__()
            self.fail = True

        def complete(self, **kwargs):
            self.calls.append(kwargs)
            if self.fail and len(self.calls) == 2:
                self.fail = False
                raise RuntimeError("simulated provider failure")
            return {
                "model": "openai/gpt-oss-120b",
                "content": "خروجی مرحله",
                "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3},
            }

    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    provider = FailsOnceProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")
    digest = hashlib.sha256(executor.build_approval_manifest(mission_id).encode("utf-8")).hexdigest()

    with pytest.raises(MissionExecutionError, match="مرحله"):
        executor.execute(mission_id, approved_scope_sha256=digest)

    rows = missions.db.execute(
        "SELECT sequence,status,attempts FROM mission_steps WHERE mission_id=? ORDER BY sequence",
        (mission_id,),
    ).fetchall()
    assert rows[0]["status"] == "completed"
    assert rows[0]["attempts"] == 1
    assert rows[1]["status"] == "failed"
    assert rows[1]["attempts"] == 1
    assert missions.get(mission_id)["status"] == "waiting_for_executor"

    result = executor.execute(mission_id, approved_scope_sha256=digest)
    rows = missions.db.execute(
        "SELECT sequence,status,attempts FROM mission_steps WHERE mission_id=? ORDER BY sequence",
        (mission_id,),
    ).fetchall()
    assert all(row["status"] == "completed" for row in rows)
    assert rows[0]["attempts"] == 1
    assert rows[1]["attempts"] == 2
    assert result["stage_count"] == len(rows)
    assert missions.get(mission_id)["status"] == "completed"
    store.close()


def test_stage_retry_limit_is_enforced(tmp_path, monkeypatch):
    class AlwaysFailsProvider(FakeProvider):
        def complete(self, **kwargs):
            self.calls.append(kwargs)
            raise RuntimeError("simulated failure")

    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    provider = AlwaysFailsProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")
    digest = hashlib.sha256(executor.build_approval_manifest(mission_id).encode("utf-8")).hexdigest()

    for _ in range(2):
        with pytest.raises(MissionExecutionError, match="مرحله"):
            executor.execute(mission_id, approved_scope_sha256=digest)

    with pytest.raises(MissionExecutionError, match="پس از 2 تلاش"):
        executor.execute(mission_id, approved_scope_sha256=digest)

    assert len(provider.calls) == 2
    assert missions.get(mission_id)["status"] == "waiting_for_executor"
    store.close()


def test_business_mission_runs_all_specialist_stages_with_stage_specific_rules(tmp_path, monkeypatch):
    from vitrin_ai.workflow import STAGES, SPECIALIST_DETAILS

    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(scope="business", title="مدیریت کل کسب‌وکار ویترین")
    mission = missions.get(mission_id)
    provider = FakeProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")

    manifest = executor.build_approval_manifest(mission_id)
    assert "S02 — تحقیق بازار" in manifest
    assert "دروازه مالک" in manifest
    assert SPECIALIST_DETAILS["S02"]["acceptance"] in manifest
    digest = hashlib.sha256(manifest.encode("utf-8")).hexdigest()

    result = executor.execute(mission_id, approved_scope_sha256=digest)

    assert mission["plan"] == [stage.title for stage in STAGES]
    assert result["stage_count"] == 15
    assert result["stages"][0]["stage_id"] == "S01"
    assert result["stages"][1]["stage_id"] == "S02"
    assert "S02 — تحقیق بازار" in Path(result["stages"][1]["artifact_path"]).read_text(encoding="utf-8")
    assert len(provider.calls) == 15
    assert provider.calls[0]["task_type"] == "strategy"
    assert provider.calls[1]["task_type"] == "research"
    assert provider.calls[6]["task_type"] == "quality_review"
    assert provider.calls[7]["task_type"] == "writing"
    assert provider.calls[12]["task_type"] == "project"
    assert "شناسه مرحله: S02" in provider.calls[1]["prompt"]
    assert "WAITING_FOR_OWNER_DECISION" in provider.calls[1]["prompt"]
    assert "وب‌گردی" in provider.calls[1]["prompt"]
    assert missions.get(mission_id)["status"] == "completed"
    assert len(missions.list_steps()) == 15
    store.close()


def test_stage_prompt_bounds_prior_context_for_free_tier_token_budget(tmp_path, monkeypatch):
    from vitrin_ai.mission_executor import MAX_STAGE_CONTEXT_CHARS, MAX_STAGE_OUTPUT_TOKENS

    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    executor = GroqMissionExecutor(missions, FakeProvider(), tmp_path / "deliveries")
    mission = missions.get(mission_id)
    prompt = executor._stage_prompt(mission, 1, mission["plan"][1], ["متن قبلی" * 5000])

    assert MAX_STAGE_CONTEXT_CHARS == 10000
    assert MAX_STAGE_OUTPUT_TOKENS == 1800
    assert len(prompt) < MAX_STAGE_CONTEXT_CHARS + 6000
    assert "بخش قدیمی‌تر سوابق" in prompt
    store.close()


def test_business_s02_blocks_unapproved_citation_before_downstream_stages(tmp_path, monkeypatch):
    class HallucinatingS02Provider(FakeProvider):
        def complete(self, **kwargs):
            self.calls.append(kwargs)
            if len(self.calls) == 2:
                content = "گزارش بازار با ارجاع https://invented.example/market"
            else:
                content = "خروجی مرحله اول با توضیح کافی برای ثبت و ادامه روند."
            return {
                "model": "openai/gpt-oss-120b",
                "content": content,
                "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
            }

    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "business.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(scope="business", title="مدیریت کسب‌وکار")
    missions.save_research_sources(mission_id, [
        SearchResult(
            query="بازار ایران", engine="duckduckgo", title="منبع مجاز",
            url="https://approved.example/report", snippet="سرنخ تأییدنشده",
            collected_at="2026-11-24T10:00:00+00:00",
        )
    ])
    provider = HallucinatingS02Provider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")
    digest = hashlib.sha256(executor.build_approval_manifest(mission_id).encode("utf-8")).hexdigest()

    with pytest.raises(MissionExecutionError, match="کنترل ایستای کیفیت"):
        executor.execute(mission_id, approved_scope_sha256=digest)

    rows = missions.db.execute(
        "SELECT sequence,status FROM mission_steps WHERE mission_id=? ORDER BY sequence",
        (mission_id,),
    ).fetchall()
    assert rows[0]["status"] == "completed"
    assert rows[1]["status"] == "failed"
    assert missions.get(mission_id)["status"] == "waiting_for_executor"
    assert len(provider.calls) == 2
    store.close()


def test_tampered_prior_stage_artifact_blocks_resume_and_marks_current_stage_failed(tmp_path, monkeypatch):
    class FailsOnceProvider(FakeProvider):
        def __init__(self):
            super().__init__()
            self.fail_second = True

        def complete(self, **kwargs):
            self.calls.append(kwargs)
            if len(self.calls) == 2 and self.fail_second:
                self.fail_second = False
                raise RuntimeError("simulated temporary failure")
            return {
                "model": "openai/gpt-oss-120b",
                "content": "خروجی مرحله با متن کافی برای ادامه روند.",
                "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3},
            }

    store, missions, mission_id = make_mission(tmp_path, monkeypatch)
    provider = FailsOnceProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")
    digest = hashlib.sha256(executor.build_approval_manifest(mission_id).encode("utf-8")).hexdigest()

    with pytest.raises(MissionExecutionError, match="مرحله"):
        executor.execute(mission_id, approved_scope_sha256=digest)

    first = missions.db.execute(
        "SELECT result FROM mission_steps WHERE mission_id=? AND sequence=1",
        (mission_id,),
    ).fetchone()
    first_result = __import__("json").loads(first["result"])
    Path(first_result["artifact_path"]).write_text("tampered", encoding="utf-8")

    with pytest.raises(MissionExecutionError, match="تمامیت فایل"):
        executor.execute(mission_id, approved_scope_sha256=digest)

    rows = missions.db.execute(
        "SELECT sequence,status FROM mission_steps WHERE mission_id=? ORDER BY sequence",
        (mission_id,),
    ).fetchall()
    assert rows[0]["status"] == "completed"
    assert rows[1]["status"] == "failed"
    assert len(provider.calls) == 2
    assert missions.get(mission_id)["status"] == "waiting_for_executor"
    store.close()
