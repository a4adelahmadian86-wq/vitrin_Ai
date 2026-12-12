from __future__ import annotations

import hashlib
import json

import pytest

from types import SimpleNamespace

from vitrin_ai import desktop


def test_groq_internal_content_execution_uses_worker_owned_database_connection(monkeypatch):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    manifest = "approved-provider-consent-manifest"
    executed = {}

    class ImmediateThread:
        def __init__(self, *, target, daemon, **kwargs):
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

    class WorkerStore:
        def __init__(self):
            self.closed = False
        def close(self):
            self.closed = True

    class Executor:
        output_root = "deliveries"
        def build_approval_manifest(self, mission_id):
            return manifest

    class WorkerExecutor:
        def __init__(self, missions, provider, output_root):
            executed["worker_missions"] = missions
            executed["worker_provider"] = provider
            executed["output_root"] = output_root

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

    worker_store = WorkerStore()
    worker_provider = object()
    worker_missions = object()
    app._open_worker_groq_provider = lambda: (worker_store, worker_provider)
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

    monkeypatch.setattr(desktop, "MissionManager", lambda store: worker_missions)
    monkeypatch.setattr(desktop, "GroqMissionExecutor", WorkerExecutor)
    monkeypatch.setattr(desktop.threading, "Thread", ImmediateThread)
    monkeypatch.setattr(
        desktop.tk, "Toplevel",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("unexpected approval dialog")),
    )
    monkeypatch.setattr(desktop.messagebox, "showinfo", lambda *args, **kwargs: None)

    app.execute_selected_mission_with_groq("mission-1", _research_ready=True)

    assert executed["mission_id"] == "mission-1"
    assert executed["digest"] == hashlib.sha256(manifest.encode("utf-8")).hexdigest()
    assert executed["worker_missions"] is worker_missions
    assert executed["worker_provider"] is worker_provider
    assert executed["output_root"] == "deliveries"
    assert worker_store.closed is True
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


def test_start_content_cycle_uses_saved_public_username_for_read_only_snapshot():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._public_channel_read_running = False
    app._api_mission_running = set()
    app._research_running = set()
    app.missions = SimpleNamespace(list_runs=lambda: [])
    app.operations = SimpleNamespace(
        get_channel_profile=lambda: {"public_channel_username": "vitrin_Ai"}
    )
    calls = []
    app.open_public_channel_overview = lambda *, auto_start: calls.append(auto_start)

    app.start_content_cycle()

    assert calls == [True]


def test_start_content_cycle_without_public_username_continues_without_snapshot():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app._public_channel_read_running = False
    app._api_mission_running = set()
    app._research_running = set()
    app.missions = SimpleNamespace(list_runs=lambda: [])
    app.operations = SimpleNamespace(
        get_channel_profile=lambda: {"public_channel_username": ""}
    )
    status_messages = []
    app.home_channel_connection_status = SimpleNamespace(
        configure=lambda **kwargs: status_messages.append(kwargs["text"])
    )
    snapshots = []
    app._create_channel_topic_mission_from_snapshot = lambda snapshot: snapshots.append(snapshot)

    app.start_content_cycle()

    assert snapshots == [None]
    assert status_messages == [
        "شناسه عمومی ثبت نشده؛ چرخه محتوا بر اساس مشخصات کانال و تحقیق عمومی شروع می‌شود."
    ]


def test_start_content_cycle_reuses_active_mission_instead_of_creating_duplicate():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.store = SimpleNamespace(get_setting=lambda key, default="": "0")
    app._public_channel_read_running = False
    app._api_mission_running = set()
    app._research_running = set()
    app.missions = SimpleNamespace(list_runs=lambda: [{
        "id": "existing-mission",
        "scope": "channel_content",
        "status": "waiting_for_web_response",
    }])
    selected = []
    app.mission_tree = SimpleNamespace(
        exists=lambda mission_id: mission_id == "existing-mission",
        selection_set=lambda mission_id: selected.append(("select", mission_id)),
        focus=lambda mission_id: selected.append(("focus", mission_id)),
    )
    app.refresh_missions = lambda: selected.append(("refresh", None))
    app.show_mission_detail = lambda: selected.append(("detail", None))
    app.mission_status = SimpleNamespace(
        configure=lambda **kwargs: selected.append(("status", kwargs["text"]))
    )
    app.open_public_channel_overview = lambda **kwargs: selected.append(("unexpected-read", kwargs))
    app._create_channel_topic_mission_from_snapshot = lambda snapshot: selected.append(("unexpected-create", snapshot))
    app._dispatch_mission = lambda mission_id: selected.append(("dispatch", mission_id)) or True

    app.start_content_cycle()

    assert selected == [
        ("refresh", None),
        ("select", "existing-mission"),
        ("focus", "existing-mission"),
        ("detail", None),
        ("status", "یک مأموریت محتوایی ناتمام پیدا شد؛ همان مأموریت انتخاب شد و چرخه تازه‌ای ساخته نشد."),
        ("dispatch", "existing-mission"),
    ]


def test_content_cycle_snapshot_creates_channel_mission_and_hands_off_to_public_research():
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    created = {}
    events = []

    class Value:
        def set(self, value):
            events.append(("scope", value))

    app.missions = SimpleNamespace(
        list_runs=lambda: [],
        create=lambda **kwargs: (created.update(kwargs) or "mission-content-cycle"),
    )
    app.operations = SimpleNamespace(
        get_channel_profile=lambda: {
            "channel_name": "ویترین خلاق",
            "content_pillars": "هوش مصنوعی، آموزش کاربردی",
        },
        channel_profile_brief=lambda: "پروفایل تأییدشده کانال",
    )
    app._scope_by_label = {"مدیریت کانال": "channel_management"}
    app.scope_choice = Value()
    app.refresh_missions = lambda: events.append(("refresh_missions", None))
    app.refresh = lambda: events.append(("refresh", None))
    app.mission_tree = SimpleNamespace(
        exists=lambda mission_id: mission_id == "mission-content-cycle",
        selection_set=lambda mission_id: events.append(("select", mission_id)),
        focus=lambda mission_id: events.append(("focus", mission_id)),
    )
    app.show_mission_detail = lambda: events.append(("detail", None))
    app.mission_status = SimpleNamespace(
        configure=lambda **kwargs: events.append(("status", kwargs["text"]))
    )
    app.groq_ai = SimpleNamespace(is_ready=lambda: False)
    app._collect_public_research_before_approval = (
        lambda mission_id, *, for_groq: events.append(("research", mission_id, for_groq))
    )

    snapshot = SimpleNamespace(posts=(), pages_read=2, more_available=True)
    mission_id = app._create_channel_topic_mission_from_snapshot(snapshot)

    assert mission_id == "mission-content-cycle"
    assert created["scope"] == "channel_management"
    assert created["title"] == "تحلیل عملکرد و انتخاب موضوعات بعدی"
    assert "پروفایل تأییدشده کانال" in created["brief"]
    assert '"pages_read": 2' in created["brief"]
    assert '"more_available": true' in created["brief"]
    assert ("research", "mission-content-cycle", False) in events
    assert ("scope", "مدیریت کانال") in events


def _delivery_fixture(tmp_path, *, draft_sources, semantic_status="model_supported_review_required"):
    supported_url = "https://example.com/reviewed-report"
    lead_url = "https://example.com/unverified-search-lead"
    page_records = (
        [{
            "url": supported_url,
            "visible_text": "این گزارش شاخص نمونه را ثبت می‌کند.",
        }]
        if semantic_status != "not_required" else []
    )
    page_snapshot_hash = desktop.research_page_snapshot_sha256(page_records)
    factual_claims = []
    if semantic_status == "model_supported_review_required":
        factual_claims.append({
            "claim": "گزارش یک شاخص را ثبت کرده است",
            "source_url": supported_url,
            "evidence_quote": "این گزارش شاخص نمونه را ثبت می‌کند",
            "kind": "direct_observation",
        })
        review = {
            "status": semantic_status,
            "review_count": 1,
            "supported_count": 1,
            "unlisted_claim_count": 0,
            "page_count": 1,
            "findings": [],
            "semantic_entailment_verified": False,
            "owner_review_required": True,
            "review_method": "alternate-production-model",
            "model": "openai/gpt-oss-20b",
        }
    elif semantic_status == "coverage_review_required":
        review = {
            "status": "coverage_review_required",
            "review_count": 0,
            "supported_count": 0,
            "unlisted_claim_count": 0,
            "page_count": 1,
            "findings": [],
            "semantic_entailment_verified": False,
            "owner_review_required": True,
            "review_method": "alternate-production-model",
            "model": "openai/gpt-oss-20b",
        }
    else:
        review = {
            "status": "not_required",
            "review_count": 0,
            "supported_count": 0,
            "unlisted_claim_count": 0,
            "page_count": 0,
            "findings": [],
            "semantic_entailment_verified": False,
            "owner_review_required": True,
        }
    review["page_snapshot_sha256"] = page_snapshot_hash
    if semantic_status in {"not_required", "coverage_review_required"}:
        factual_claims = [{
            "claim": "سرنخ جست‌وجو",
            "source_url": lead_url,
            "evidence_quote": "این فقط یک snippet جست‌وجو است",
            "kind": "unverified_lead",
        }]
    ledger = (
        "[[VITRIN_CLAIM_EVIDENCE]]\n"
        + json.dumps({"claims": factual_claims, "limitations": []}, ensure_ascii=False)
        + "\n[[/VITRIN_CLAIM_EVIDENCE]]"
    )
    s02_path = tmp_path / "s02.md"
    s02_path.write_text("# S02\n\n" + ledger, encoding="utf-8")
    s02_bytes = s02_path.read_bytes()
    s02_stage = {
        "stage": 1,
        "stage_id": "S02",
        "title": "تحقیق عمومی",
        "artifact_path": str(s02_path),
        "artifact_sha256": hashlib.sha256(s02_bytes).hexdigest(),
        "semantic_review_model": review.get("model"),
        "quality_gate": {
            "status": "traceable_review_required",
            "page_snapshot_sha256": page_snapshot_hash,
            "claim_evidence": {
                "status": "traceable_review_required",
                "claim_count": len(factual_claims),
                "traceable_claim_count": len(factual_claims),
                "findings": [],
                "semantic_entailment_verified": False,
            },
            "semantic_review": review,
        },
    }
    draft_payload = {
        "selected_topic": "موضوع آموزشی",
        "title": "عنوان آموزشی",
        "body": "عنوان آموزشی\n\nمتن عمومی برای انتشار",
        "cta": "",
        "hashtags": [],
        "source_urls": draft_sources,
        "visual_brief": "",
    }
    draft_text = (
        "[[VITRIN_SELECTED_TOPIC_DRAFT]]\n"
        + json.dumps(draft_payload, ensure_ascii=False)
        + "\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
    )
    final_path = tmp_path / "final.md"
    final_path.write_text(draft_text, encoding="utf-8")
    final_bytes = final_path.read_bytes()
    result = {
        "artifact_path": str(final_path),
        "artifact_sha256": hashlib.sha256(final_bytes).hexdigest(),
        "stage_count": 2,
        "stages": [
            s02_stage,
            {
                "stage": 2,
                "title": "تولید پیش‌نویس",
                "model": "openai/gpt-oss-120b",
                "artifact_path": str(final_path),
                "artifact_sha256": hashlib.sha256(final_bytes).hexdigest(),
                "draft_semantic_review_model": "openai/gpt-oss-20b",
                "quality_gate": {
                    "status": "passed",
                    "draft_semantic_review": {
                        "status": "no_factual_assertions_review_required",
                        "assertion_count": 0,
                        "supported_count": 0,
                        "unmapped_assertion_count": 0,
                        "findings": [],
                        "semantic_entailment_verified": False,
                        "owner_review_required": True,
                        "review_method": "alternate-production-model",
                        "model": "openai/gpt-oss-20b",
                        "page_snapshot_sha256": page_snapshot_hash,
                    },
                },
            },
        ],
    }
    captured = {}
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.missions = SimpleNamespace(
        get=lambda mission_id: {
            "id": mission_id,
            "scope": "channel_content",
            "plan": ["تحقیق عمومی", "تولید پیش‌نویس"],
            "brief": "",
        },
        list_research_sources=lambda mission_id: [{"url": lead_url, "snippet": "سرنخ"}],
        list_research_pages=lambda mission_id: page_records,
    )
    app.operations = SimpleNamespace(
        create_content_draft=lambda **kwargs: (captured.update(kwargs) or "draft-1")
    )
    return app, result, captured, supported_url, lead_url


def test_groq_draft_library_import_attaches_only_second_model_reviewed_sources(tmp_path):
    app, result, captured, supported_url, lead_url = _delivery_fixture(
        tmp_path, draft_sources=["https://EXAMPLE.com/reviewed-report#claim"]
    )

    draft_id = app._save_delivery_to_content_library("mission-1", result)

    assert draft_id == "draft-1"
    assert captured["claim_reviewed"] is True
    assert captured["sources"] == ["mission://mission-1", supported_url]
    assert lead_url not in captured["sources"]


def test_groq_draft_library_import_rejects_registered_but_unreviewed_lead_url(tmp_path):
    app, result, captured, supported_url, lead_url = _delivery_fixture(
        tmp_path, draft_sources=["https://example.com/unverified-search-lead"]
    )

    with pytest.raises(desktop.OperationsError, match="بازبینی مدل دوم"):
        app._save_delivery_to_content_library("mission-1", result)

    assert captured == {}


def test_groq_draft_library_import_rejects_tampered_s02_evidence_artifact(tmp_path):
    app, result, captured, supported_url, lead_url = _delivery_fixture(
        tmp_path, draft_sources=["https://example.com/reviewed-report"]
    )
    s02_path = tmp_path / "s02.md"
    s02_path.write_text(s02_path.read_text(encoding="utf-8") + "\\ntampered", encoding="utf-8")

    with pytest.raises(desktop.OperationsError, match="تمامیت فایل شواهد مرحله تحقیق"):
        app._save_delivery_to_content_library("mission-1", result)

    assert captured == {}


def test_groq_draft_library_import_does_not_promote_unverified_leads_when_no_claims_exist(tmp_path):
    app, result, captured, supported_url, lead_url = _delivery_fixture(
        tmp_path, draft_sources=[], semantic_status="coverage_review_required"
    )

    draft_id = app._save_delivery_to_content_library("mission-1", result)

    assert draft_id == "draft-1"
    assert captured["sources"] == ["mission://mission-1"]
    assert lead_url not in captured["sources"]
    assert supported_url not in captured["sources"]



def test_groq_draft_library_import_requires_final_draft_semantic_review(tmp_path):
    app, result, captured, supported_url, lead_url = _delivery_fixture(
        tmp_path, draft_sources=[]
    )
    del result["stages"][-1]["quality_gate"]["draft_semantic_review"]

    with pytest.raises(desktop.OperationsError, match="بازبینی مدل دوم برای ادعاهای متن نهایی"):
        app._save_delivery_to_content_library("mission-1", result)

    assert captured == {}


def test_groq_draft_library_import_rejects_unmapped_final_draft_assertions(tmp_path):
    app, result, captured, supported_url, lead_url = _delivery_fixture(
        tmp_path, draft_sources=[]
    )
    result["stages"][-1]["quality_gate"]["draft_semantic_review"].update({
        "status": "blocked",
        "unmapped_assertion_count": 1,
        "findings": [{
            "severity": "blocker",
            "code": "unmapped_draft_assertion",
            "message": "ادعای بدون پشتوانه",
        }],
    })

    with pytest.raises(desktop.OperationsError, match="بازبینی مدل دوم برای ادعاهای متن نهایی"):
        app._save_delivery_to_content_library("mission-1", result)

    assert captured == {}



def test_groq_draft_library_import_rejects_changed_research_page_snapshot(tmp_path):
    app, result, captured, supported_url, lead_url = _delivery_fixture(
        tmp_path, draft_sources=[]
    )
    app.missions.list_research_pages = lambda mission_id: [{
        "url": supported_url,
        "visible_text": "متن صفحه پس از بازبینی تغییر داده شده است.",
    }]

    with pytest.raises(desktop.OperationsError, match="متن صفحات تحقیق پس از بازبینی تغییر کرده است"):
        app._save_delivery_to_content_library("mission-1", result)

    assert captured == {}



@pytest.mark.parametrize(
    ("draft_model", "review_model"),
    [
        ("unapproved/model", "openai/gpt-oss-20b"),
        ("openai/gpt-oss-120b", "openai/gpt-oss-120b"),
    ],
)
def test_groq_draft_library_import_rejects_unapproved_or_non_alternate_review_model(
    tmp_path, draft_model, review_model
):
    app, result, captured, supported_url, lead_url = _delivery_fixture(
        tmp_path, draft_sources=[]
    )
    final_stage = result["stages"][-1]
    final_stage["model"] = draft_model
    final_stage["draft_semantic_review_model"] = review_model
    final_stage["quality_gate"]["draft_semantic_review"]["model"] = review_model

    with pytest.raises(
        desktop.OperationsError,
        match="بازبینی مدل دوم برای ادعاهای متن نهایی",
    ):
        app._save_delivery_to_content_library("mission-1", result)

    assert captured == {}



def test_groq_draft_library_import_rejects_mismatched_s02_review_snapshot_hash(tmp_path):
    app, result, captured, supported_url, lead_url = _delivery_fixture(
        tmp_path, draft_sources=[]
    )
    result["stages"][0]["quality_gate"]["semantic_review"]["page_snapshot_sha256"] = "0" * 64

    with pytest.raises(
        desktop.OperationsError,
        match="متن صفحات تحقیق پس از بازبینی تغییر کرده است",
    ):
        app._save_delivery_to_content_library("mission-1", result)

    assert captured == {}



def test_manual_web_delivery_import_revalidates_all_review_blocks(tmp_path):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    captured = {}
    app.missions = SimpleNamespace(
        get=lambda mission_id: {
            "scope": "channel_content",
            "brief": "",
            "plan": [],
        },
        list_research_sources=lambda mission_id: [],
        list_research_pages=lambda mission_id: [],
    )
    app.operations = SimpleNamespace(
        create_content_draft=lambda **kwargs: captured.update(kwargs) or "draft-web-1"
    )
    response = (
        "# گزارش دستی\n"
        + "[[VITRIN_SELECTED_TOPIC_DRAFT]]\n"
        + json.dumps({
            "selected_topic": "موضوع عمومی",
            "title": "عنوان عمومی",
            "body": "عنوان عمومی\n\nمتن عمومی بدون ادعای factual",
            "cta": "",
            "hashtags": [],
            "source_urls": [],
            "visual_brief": "",
        }, ensure_ascii=False)
        + "\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
        + "\n[[VITRIN_CLAIM_EVIDENCE]]\n"
        + json.dumps({
            "claims": [],
            "limitations": ["در این پیش‌نویس ادعای factual ثبت نشده است."],
        }, ensure_ascii=False)
        + "\n[[/VITRIN_CLAIM_EVIDENCE]]"
        + "\n[[VITRIN_SEMANTIC_REVIEW]]\n"
        + json.dumps({"reviews": [], "unlisted_claims": []}, ensure_ascii=False)
        + "\n[[/VITRIN_SEMANTIC_REVIEW]]"
        + "\n[[VITRIN_DRAFT_SEMANTIC_REVIEW]]\n"
        + json.dumps({"assertions": [], "unmapped_assertions": []}, ensure_ascii=False)
        + "\n[[/VITRIN_DRAFT_SEMANTIC_REVIEW]]"
    )
    artifact = tmp_path / "web-delivery.md"
    artifact.write_text(response, encoding="utf-8")
    payload = artifact.read_bytes()
    result = {
        "artifact_path": str(artifact),
        "artifact_sha256": hashlib.sha256(payload).hexdigest(),
        "model": "ChatGPT Web",
        "review_method": "same-model-self-review",
        "claim_evidence_status": "traceable_review_required",
        "research_review_status": "not_required",
        "final_draft_review_status": "no_factual_assertions_review_required",
    }

    draft_id = app._save_delivery_to_content_library("mission-web", result)

    assert draft_id == "draft-web-1"
    assert captured["title"] == "عنوان عمومی"
    assert captured["body"] == "عنوان عمومی\n\nمتن عمومی بدون ادعای factual"
    assert captured["visual_brief"] == ""
    assert captured["claim_reviewed"] is True


def test_manual_web_delivery_import_rejects_missing_review_block(tmp_path):
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.missions = SimpleNamespace(
        get=lambda mission_id: {
            "scope": "channel_content",
            "brief": "",
            "plan": [],
        },
        list_research_sources=lambda mission_id: [],
        list_research_pages=lambda mission_id: [],
    )
    app.operations = SimpleNamespace(
        create_content_draft=lambda **kwargs: pytest.fail("invalid manual delivery was imported")
    )
    response = (
        "[[VITRIN_SELECTED_TOPIC_DRAFT]]\n"
        + json.dumps({
            "selected_topic": "موضوع عمومی",
            "title": "عنوان عمومی",
            "body": "عنوان عمومی\n\nمتن عمومی",
            "cta": "",
            "hashtags": [],
            "source_urls": [],
            "visual_brief": "",
        }, ensure_ascii=False)
        + "\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
    )
    artifact = tmp_path / "missing-review.md"
    artifact.write_text(response, encoding="utf-8")
    payload = artifact.read_bytes()
    result = {
        "artifact_path": str(artifact),
        "artifact_sha256": hashlib.sha256(payload).hexdigest(),
        "model": "ChatGPT Web",
        "review_method": "same-model-self-review",
    }

    with pytest.raises(desktop.OperationsError, match="بلوک بازبینی"):
        app._save_delivery_to_content_library("mission-web", result)
