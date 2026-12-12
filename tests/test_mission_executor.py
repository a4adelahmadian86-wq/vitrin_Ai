import hashlib
import json
from pathlib import Path

import pytest

from vitrin_ai.mission_executor import GroqMissionExecutor, MissionExecutionError
from vitrin_ai.missions import MissionManager
from vitrin_ai.store import Store
from vitrin_ai.research import SearchResult


def _provider_content(kwargs, fallback):
    if "VITRIN_CLAIM_EVIDENCE" not in kwargs.get("prompt", ""):
        return fallback
    return (
        "[[VITRIN_CLAIM_EVIDENCE]]\n"
        + json.dumps({
            "claims": [],
            "limitations": ["این یک خروجی آزمایشی است؛ در این آزمون منبع عمومی کافی ثبت نشده است."],
        }, ensure_ascii=False)
        + "\n[[/VITRIN_CLAIM_EVIDENCE]]"
    )


class FakeProvider:
    def __init__(self, *, ready=True):
        self.ready = ready
        self.calls = []

    def is_ready(self):
        return self.ready

    def selected_model(self):
        from vitrin_ai.ai_provider import PRIMARY_MODEL

        return PRIMARY_MODEL

    def complete(self, **kwargs):
        self.calls.append(kwargs)
        prompt = kwargs.get("prompt", "")
        if "VITRIN_DRAFT_SEMANTIC_REVIEW" in prompt:
            content = (
                "[[VITRIN_DRAFT_SEMANTIC_REVIEW]]\n"
                + json.dumps({"assertions": [], "unmapped_assertions": []}, ensure_ascii=False)
                + "\n[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"
            )
        elif "VITRIN_SELECTED_TOPIC_DRAFT" in prompt:
            content = (
                "[[VITRIN_SELECTED_TOPIC_DRAFT]]\n"
                + json.dumps({
                    "selected_topic": "موضوع عمومی",
                    "title": "عنوان عمومی",
                    "body": "عنوان عمومی\n\nیک نکته کاربردی برای شروع کار با ابزارهای هوش مصنوعی.",
                    "cta": "",
                    "hashtags": [],
                    "source_urls": [],
                    "visual_brief": (
                        "نوع رسانه: تصویر ثابت\n"
                        "هدف ارتباطی: نمایش یک نکته کاربردی بدون ادعای بیرونی\n"
                        "سوژه اصلی: میز کار ساده با لپ‌تاپ\n"
                        "ترکیب‌بندی: قاب عمودی و خلوت با سوژه در مرکز\n"
                        "نسبت تصویر: 4:5\n"
                        "ابعاد پیشنهادی فایل: 1080×1350 px\n"
                        "پرامپت آماده کپی: یک تصویر مینیمال از میز کار و لپ‌تاپ با نور نرم بساز؛ بدون نوشته داخل تصویر.\n"
                        "پالت رنگ: آبی و خاکستری خنثی\n"
                        "متن دقیق روی رسانه: ندارد\n"
                        "فضای امن متن فارسی: نیاز نیست\n"
                        "متن جایگزین: میز کار ساده با لپ‌تاپ در پس‌زمینه روشن\n"
                        "نماها/فریم‌ها: یک قاب ثابت\n"
                        "محدودیت‌ها: بدون لوگوی ساختگی، آمار یا سبک دارای حق نشر."
                    ),
                }, ensure_ascii=False)
                + "\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
            )
        elif "VITRIN_SEMANTIC_REVIEW" in prompt:
            content = (
                "[[VITRIN_SEMANTIC_REVIEW]]\n"
                + json.dumps({"reviews": [], "unlisted_claims": []}, ensure_ascii=False)
                + "\n[[/VITRIN_SEMANTIC_REVIEW]]"
            )
        else:
            content = _provider_content(kwargs, "# نتیجه\n\nاین یک خروجی آزمایشی است.")
        return {
            "model": kwargs.get("evaluation_model") or self.selected_model(),
            "content": content,
            "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
        }

def make_mission(tmp_path, monkeypatch, *, attachments=()):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(
        scope="channel_content" if attachments else "market_research",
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
                "content": _provider_content(kwargs, "خروجی مرحله"),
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
                "content": _provider_content(kwargs, "خروجی مرحله با متن کافی برای ادامه روند."),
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
    first_result = json.loads(first["result"])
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


def test_channel_content_research_stage_uses_research_task_and_public_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(
        scope="channel_content", title="انتخاب موضوع", brief="تحلیل و تولید محتوای عمومی"
    )
    source = SearchResult(
        query="روندهای محتوای هوش مصنوعی",
        engine="duckduckgo",
        title="روندهای محتوای هوش مصنوعی",
        url="https://example.com/trends",
        snippet="سرنخ عمومی و تأییدنشده",
        collected_at="2026-11-25T06:00:00+00:00",
    )
    missions.save_research_sources(mission_id, [source])

    class CitingProvider(FakeProvider):
        def complete(self, **kwargs):
            response = super().complete(**kwargs)
            if kwargs["task_type"] == "research":
                response["content"] = (
                    "[[VITRIN_CLAIM_EVIDENCE]]\n"
                    + json.dumps({
                        "claims": [{
                            "claim": "یک سرنخ اولیه درباره روند محتوا",
                            "source_url": "https://example.com/trends",
                            "evidence_quote": "سرنخ عمومی و تأییدنشده",
                            "kind": "unverified_lead",
                        }],
                        "limitations": ["snippet به‌تنهایی واقعیت را اثبات نمی‌کند"],
                    }, ensure_ascii=False)
                    + "\n[[/VITRIN_CLAIM_EVIDENCE]]"
                )
            return response

    provider = CitingProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")
    manifest = executor.build_approval_manifest(mission_id)
    assert "سرنخ‌های جست‌وجوی عمومی ثبت‌شده" in manifest
    assert "سرنخ عمومی و تأییدنشده" in manifest
    assert "هیچ منبع عمومی از Firefox" not in manifest
    digest = hashlib.sha256(manifest.encode("utf-8")).hexdigest()
    result = executor.execute(mission_id, approved_scope_sha256=digest)
    assert provider.calls[1]["task_type"] == "research"
    assert "endpoint ثابت DuckDuckGo" in provider.calls[1]["prompt"]
    assert "فقط snippetهای endpoint ثابت DuckDuckGo موجودند" in provider.calls[1]["prompt"]
    assert "نه متن صفحه یا مدرک factual" in provider.calls[1]["prompt"]
    assert "هیچ نتیجه عمومی قابل‌مشاهده‌ای از Firefox" not in provider.calls[1]["prompt"]
    assert "https://example.com/trends" in provider.calls[1]["prompt"]
    assert "VITRIN_CLAIM_EVIDENCE" in provider.calls[1]["prompt"]
    assert "## الزام خروجی" not in provider.calls[1]["prompt"]
    assert "در پایان، موارد قابل راستی‌آزمایی و مجهولات را فهرست کن" not in provider.calls[1]["prompt"]
    assert "مسدود به علت نبود داده/دسترسی" not in provider.calls[1]["prompt"]
    assert "limitations دفتر شواهد" in provider.calls[1]["prompt"]
    final_draft_call = next(
        call for call in provider.calls
        if "VITRIN_SELECTED_TOPIC_DRAFT" in call["prompt"]
    )
    assert "unverified_lead فقط سرنخ انتخاب موضوع است" in final_draft_call["prompt"]
    assert "source_urls فقط URLهای ادعاهای factual پشتیبانی‌شده باشد" in final_draft_call["prompt"]
    assert provider.calls[-1]["task_type"] == "quality_review"
    assert '"media_brief":' in provider.calls[-1]["prompt"]
    assert "متن دقیق روی رسانه: ندارد" in provider.calls[-1]["prompt"]
    assert result["stages"][1]["stage_id"] == "S02"
    assert result["stages"][1]["quality_gate"]["status"] == "traceable_review_required"
    assert result["stages"][1]["quality_gate"]["claim_evidence"]["semantic_entailment_verified"] is False
    from vitrin_ai.quality import research_page_snapshot_sha256
    assert (
        result["stages"][-1]["quality_gate"]["draft_semantic_review"]["page_snapshot_sha256"]
        == research_page_snapshot_sha256(missions.list_research_pages(mission_id))
    )
    assert "- تحقیق S02:" in Path(result["artifact_path"]).read_text(encoding="utf-8")
    assert result["stage_count"] == len(missions.get(mission_id)["plan"])
    store.close()


@pytest.mark.parametrize(
    "scope",
    ["channel_management", "channel_content", "marketing", "market_research"],
)
def test_every_channel_scope_blocks_unapproved_urls_in_its_s02_stage(
    tmp_path, monkeypatch, scope
):
    from vitrin_ai.mission_executor import CHANNEL_RESEARCH_STAGE_INDEX

    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / f"{scope}.sqlite3")
    missions = MissionManager(store)
    mission_id = missions.create(
        scope=scope, title="تحقیق محتوای کانال", brief="فقط منابع عمومی"
    )
    source = SearchResult(
        query="منبع مجاز",
        engine="duckduckgo",
        title="منبع مجاز",
        url="https://approved.example/source",
        snippet="سرنخ عمومی",
        collected_at="2026-12-03T00:00:00+00:00",
    )
    missions.save_research_sources(mission_id, [source])

    class UnapprovedSourceProvider(FakeProvider):
        def complete(self, **kwargs):
            self.calls.append(kwargs)
            return {
                "model": "openai/gpt-oss-120b",
                "content": "ادعا با منبع https://unapproved.example/claim",
                "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3},
            }

    provider = UnapprovedSourceProvider()
    executor = GroqMissionExecutor(missions, provider, tmp_path / "deliveries")
    digest = hashlib.sha256(
        executor.build_approval_manifest(mission_id).encode("utf-8")
    ).hexdigest()

    with pytest.raises(MissionExecutionError, match="کنترل ایستای کیفیت"):
        executor.execute(mission_id, approved_scope_sha256=digest)

    research_index = CHANNEL_RESEARCH_STAGE_INDEX[scope]
    assert len(provider.calls) == research_index + 1
    rows = missions.db.execute(
        "SELECT sequence,status FROM mission_steps WHERE mission_id=? ORDER BY sequence",
        (mission_id,),
    ).fetchall()
    assert rows[research_index]["status"] == "failed"
    assert missions.get(mission_id)["status"] == "waiting_for_executor"
    store.close()



def test_channel_content_final_draft_contract_uses_real_prompt_newlines(tmp_path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.missions.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    try:
        missions = MissionManager(store)
        mission_id = missions.create(
            scope="channel_content",
            title="تولید محتوای کانال",
            brief="یک موضوع مستند برای کانال آماده کن.",
        )
        mission = missions.get(mission_id)
        executor = GroqMissionExecutor(missions, FakeProvider(), tmp_path / "deliveries")

        prompt = executor._stage_prompt(
            mission, len(mission["plan"]) - 1, mission["plan"][-1], []
        )

        assert "\n## قرارداد الزامی تحویل پیش‌نویس نهایی کانال\n" in prompt
        assert "[[VITRIN_SELECTED_TOPIC_DRAFT]]\n{" in prompt
        assert "[[/VITRIN_SELECTED_TOPIC_DRAFT]]\n" in prompt
        assert '"visual_brief": "..."' in prompt
        assert "پرامپت آماده کپی" in prompt
        assert "متن جایگزین" in prompt
        assert "متن فارسی را داخل تصویر رسم کند" in prompt
        assert "این‌ها پیشنهاد تولیدند، نه ادعای محدودیت رسمی ایتا" in prompt
        assert "وانمود نکن فایل رسانه واقعاً تولید یا ذخیره شده است" in prompt
        assert "تولید دستی تصویر/ویدئو" in prompt
        assert "این فعلاً توسط کارفرما نبوده و خودمون فرضی ساختیم" in prompt
        assert r"\n## قرارداد الزامی تحویل پیش‌نویس نهایی کانال" not in prompt
    finally:
        store.close()



def test_s02_semantic_review_uses_alternate_approved_model_for_page_claims():
    from vitrin_ai.ai_provider import FAST_MODEL, PRIMARY_MODEL

    class ReviewProvider:
        def __init__(self):
            self.call = None

        def selected_model(self):
            return PRIMARY_MODEL

        def complete(self, **kwargs):
            self.call = kwargs
            return {
                "model": FAST_MODEL,
                "content": (
                    "[[VITRIN_SEMANTIC_REVIEW]]\n"
                    + json.dumps({
                        "reviews": [{
                            "claim_index": 1,
                            "verdict": "supported",
                            "reason": "متن صفحه همان مقدار را صریحاً ثبت کرده است.",
                        }],
                        "unlisted_claims": [],
                    }, ensure_ascii=False)
                    + "\n[[/VITRIN_SEMANTIC_REVIEW]]"
                ),
                "usage": {"prompt_tokens": 120, "completion_tokens": 80, "total_tokens": 200},
            }

    provider = ReviewProvider()
    executor = GroqMissionExecutor.__new__(GroqMissionExecutor)
    executor.provider = provider
    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"گزارش می‌گوید رشد سالانه ۱۲ درصد بوده است","source_url":"HTTPS://EXAMPLE.COM/report#source-fragment","evidence_quote":"این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","kind":"direct_observation"}],"limitations":[]} 
[[/VITRIN_CLAIM_EVIDENCE]]"""
    page_records = [{
        "url": "https://example.com/report#top",
        "visible_text": "مقدمه. این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است. پایان.",
    }]
    result = executor._review_s02_semantics(ledger, page_records)
    from vitrin_ai.quality import research_page_snapshot_sha256
    assert result["result"]["page_snapshot_sha256"] == research_page_snapshot_sha256(page_records)
    assert provider.call["task_type"] == "quality_review"
    assert provider.call["evaluation_model"] == FAST_MODEL
    assert result["model"] == FAST_MODEL
    assert result["result"]["status"] == "model_supported_review_required"
    assert result["result"]["semantic_entailment_verified"] is False
    assert result["usage"]["total_tokens"] == 200


def test_s02_semantic_review_matches_normalized_claim_and_page_urls():
    from vitrin_ai.ai_provider import FAST_MODEL, PRIMARY_MODEL

    class ReviewProvider:
        def selected_model(self):
            return PRIMARY_MODEL

        def complete(self, **kwargs):
            return {
                "model": FAST_MODEL,
                "content": (
                    "[[VITRIN_SEMANTIC_REVIEW]]\n"
                    + json.dumps({
                        "reviews": [{
                            "claim_index": 1,
                            "verdict": "supported",
                            "reason": "نقل‌قول در متن صفحه وجود دارد.",
                        }],
                        "unlisted_claims": [],
                    }, ensure_ascii=False)
                    + "\n[[/VITRIN_SEMANTIC_REVIEW]]"
                ),
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            }

    executor = GroqMissionExecutor.__new__(GroqMissionExecutor)
    executor.provider = ReviewProvider()
    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"گزارش می‌گوید رشد سالانه ۱۲ درصد بوده است","source_url":"HTTPS://EXAMPLE.COM/report#claim","evidence_quote":"این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","kind":"direct_observation"}],"limitations":[]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = executor._review_s02_semantics(
        ledger,
        [{
            "url": "https://example.com/report#captured",
            "visible_text": "این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است.",
        }],
    )
    assert result["result"]["status"] == "model_supported_review_required"



def test_s02_semantic_review_scans_pages_even_when_ledger_has_no_factual_claims():
    from vitrin_ai.ai_provider import FAST_MODEL, PRIMARY_MODEL

    class ReviewProvider:
        def __init__(self):
            self.call = None

        def selected_model(self):
            return PRIMARY_MODEL

        def complete(self, **kwargs):
            self.call = kwargs
            return {
                "model": FAST_MODEL,
                "content": (
                    "[[VITRIN_SEMANTIC_REVIEW]]\n"
                    + json.dumps({"reviews": [], "unlisted_claims": []}, ensure_ascii=False)
                    + "\n[[/VITRIN_SEMANTIC_REVIEW]]"
                ),
                "usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30},
            }

    executor = GroqMissionExecutor.__new__(GroqMissionExecutor)
    provider = ReviewProvider()
    executor.provider = provider
    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"سرنخ اولیه","source_url":"https://example.com/report","evidence_quote":"گزارش سالانه نمونه","kind":"unverified_lead"}],"limitations":[]} 
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = executor._review_s02_semantics(
        ledger,
        [{
            "url": "https://example.com/report",
            "visible_text": "گزارش سالانه نمونه، بدون گزاره factual مرتبط دیگر.",
        }],
        mission_title="تحقیق درباره موضوع آموزشی",
    )
    assert provider.call["evaluation_model"] == FAST_MODEL
    assert "captured_pages" in provider.call["prompt"]
    assert result["result"]["status"] == "coverage_review_required"
    assert result["usage"]["total_tokens"] == 30


def test_s02_semantic_review_blocks_when_second_model_finds_unlisted_fact():
    from vitrin_ai.ai_provider import FAST_MODEL, PRIMARY_MODEL

    class ReviewProvider:
        def selected_model(self):
            return PRIMARY_MODEL

        def complete(self, **kwargs):
            return {
                "model": FAST_MODEL,
                "content": (
                    "[[VITRIN_SEMANTIC_REVIEW]]\n"
                    + json.dumps({
                        "reviews": [],
                        "unlisted_claims": [{
                            "source_url": "https://example.com/report",
                            "claim": "رشد درآمد در سال گذشته ۱۸ درصد بوده است",
                            "evidence_quote": "رشد درآمد در سال گذشته ۱۸ درصد بوده است",
                            "reason": "این گزاره factual در دفتر ثبت نشده است.",
                        }],
                    }, ensure_ascii=False)
                    + "\n[[/VITRIN_SEMANTIC_REVIEW]]"
                ),
                "usage": {"prompt_tokens": 20, "completion_tokens": 20, "total_tokens": 40},
            }

    executor = GroqMissionExecutor.__new__(GroqMissionExecutor)
    executor.provider = ReviewProvider()
    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"سرنخ اولیه","source_url":"https://example.com/report","evidence_quote":"گزارش سالانه نمونه","kind":"unverified_lead"}],"limitations":[]} 
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = executor._review_s02_semantics(
        ledger,
        [{
            "url": "https://example.com/report",
            "visible_text": "گزارش سالانه نمونه؛ رشد درآمد در سال گذشته ۱۸ درصد بوده است.",
        }],
        mission_title="تحقیق درباره موضوع آموزشی",
    )
    assert result["result"]["status"] == "blocked"
    assert any(
        item["code"] == "unlisted_source_claim"
        for item in result["result"]["findings"]
    )



def test_final_draft_semantic_review_maps_post_claim_to_supported_ledger_claim():
    from vitrin_ai.ai_provider import FAST_MODEL, PRIMARY_MODEL

    class ReviewProvider:
        def __init__(self):
            self.call = None

        def selected_model(self):
            return PRIMARY_MODEL

        def complete(self, **kwargs):
            self.call = kwargs
            return {
                "model": FAST_MODEL,
                "content": (
                    "[[VITRIN_DRAFT_SEMANTIC_REVIEW]]\n"
                    + json.dumps({
                        "assertions": [{
                            "assertion_index": 1,
                            "assertion": "این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است.",
                            "claim_index": 1,
                            "verdict": "supported",
                            "reason": "مقدار و نسبت‌دادن ادعا با شاهد یکسان است.",
                        }],
                        "unmapped_assertions": [],
                    }, ensure_ascii=False)
                    + "\n[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"
                ),
                "usage": {"prompt_tokens": 30, "completion_tokens": 20, "total_tokens": 50},
            }

    executor = GroqMissionExecutor.__new__(GroqMissionExecutor)
    provider = ReviewProvider()
    executor.provider = provider
    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","source_url":"https://example.com/report","evidence_quote":"این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است","kind":"direct_observation"}],"limitations":[]} 
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = executor._review_final_draft_semantics(
        "عنوان پست\n\nاین گزارش رشد سالانه ۱۲ درصد را ثبت کرده است.",
        ledger,
        [{
            "url": "https://example.com/report",
            "visible_text": "این گزارش رشد سالانه ۱۲ درصد را ثبت کرده است.",
        }],
        ["https://example.com/report"],
        PRIMARY_MODEL,
    )
    assert provider.call["evaluation_model"] == FAST_MODEL
    assert "supported_claims" in provider.call["prompt"]
    assert result["result"]["status"] == "draft_claims_supported_review_required"
    assert result["usage"]["total_tokens"] == 50


def test_final_draft_semantic_review_blocks_unmapped_post_claim():
    from vitrin_ai.ai_provider import FAST_MODEL, PRIMARY_MODEL

    class ReviewProvider:
        def selected_model(self):
            return PRIMARY_MODEL

        def complete(self, **kwargs):
            return {
                "model": FAST_MODEL,
                "content": (
                    "[[VITRIN_DRAFT_SEMANTIC_REVIEW]]\n"
                    + json.dumps({
                        "assertions": [],
                        "unmapped_assertions": [{
                            "assertion": "فروش شرکت در سال گذشته ۱۸ درصد رشد کرد.",
                            "verdict": "unsupported",
                            "reason": "دفتر شواهد ادعای پشتیبانی‌شده‌ای برای آن ندارد.",
                        }],
                    }, ensure_ascii=False)
                    + "\n[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"
                ),
                "usage": {"prompt_tokens": 30, "completion_tokens": 20, "total_tokens": 50},
            }

    executor = GroqMissionExecutor.__new__(GroqMissionExecutor)
    executor.provider = ReviewProvider()
    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["هیچ ادعای factual پشتیبانی‌شده‌ای ثبت نشده است."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""
    result = executor._review_final_draft_semantics(
        "عنوان پست\n\nفروش شرکت در سال گذشته ۱۸ درصد رشد کرد.",
        ledger,
        [],
        [],
        PRIMARY_MODEL,
    )
    assert result["result"]["status"] == "blocked"
    assert any(
        item["code"] == "unmapped_draft_assertion"
        for item in result["result"]["findings"]
    )



@pytest.mark.parametrize(
    ("actual_model", "review_content", "expected_code"),
    [
        ("openai/gpt-oss-20b", None, "invalid_draft_review_response"),
        ("openai/gpt-oss-120b", "پاسخ مدل دوم", "unexpected_draft_review_model"),
    ],
)
def test_final_draft_semantic_review_retains_usage_and_blocks_invalid_responses(
    actual_model, review_content, expected_code
):
    from vitrin_ai.ai_provider import PRIMARY_MODEL

    class ReviewProvider:
        def complete(self, **kwargs):
            return {
                "model": actual_model,
                "content": review_content,
                "usage": {
                    "prompt_tokens": 30,
                    "completion_tokens": 20,
                    "total_tokens": 50,
                },
            }

    executor = GroqMissionExecutor.__new__(GroqMissionExecutor)
    executor.provider = ReviewProvider()
    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[],"limitations":["در این آزمون ادعای factual وجود ندارد."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""

    result = executor._review_final_draft_semantics(
        "عنوان پست\\n\\nمتن عمومی",
        ledger,
        [],
        [],
        PRIMARY_MODEL,
    )

    assert result["result"]["status"] == "blocked"
    assert result["result"]["findings"][0]["code"] == expected_code
    assert result["usage"]["total_tokens"] == 50



def test_s02_no_review_path_still_records_empty_page_snapshot_hash():
    from vitrin_ai.quality import research_page_snapshot_sha256

    provider = FakeProvider()
    executor = GroqMissionExecutor.__new__(GroqMissionExecutor)
    executor.provider = provider
    ledger = """[[VITRIN_CLAIM_EVIDENCE]]
{"claims":[{"claim":"سرنخ موضوعی","source_url":"https://example.com/lead","evidence_quote":"snippet عمومی","kind":"unverified_lead"}],"limitations":["snippet اثبات واقعیت نیست."]}
[[/VITRIN_CLAIM_EVIDENCE]]"""

    result = executor._review_s02_semantics(ledger, [])

    assert result["result"]["status"] == "not_required"
    assert result["result"]["page_snapshot_sha256"] == research_page_snapshot_sha256([])
    assert result["usage"]["total_tokens"] == 0
    assert provider.calls == []
