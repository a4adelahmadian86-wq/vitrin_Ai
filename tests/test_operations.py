from pathlib import Path
import json
import csv

import pytest

from vitrin_ai.store import Store
from vitrin_ai.operations import BusinessOperations, OperationsError


def setup_ops(tmp_path: Path):
    store = Store(tmp_path / "ops.sqlite3")
    return store, BusinessOperations(store)


def make_offer(ops, *, sensitive=False):
    segment = ops.create_segment(
        name="کسب‌وکار کوچک", problem="نیاز به محتوای مستمر",
        urgency="متوسط", access_notes="دسترسی عمومی",
    )
    offer = ops.create_offer(
        title="بسته محتوای آزمایشی", customer_outcome="محتوای مستند",
        scope="سه محتوای آزمایشی", segment_id=segment,
        sensitive=sensitive,
    )
    return segment, offer


def pass_offer_tests(ops, offer, *, independent=True):
    for scenario in ("normal", "incomplete", "edge"):
        ops.add_capability_test(
            offer_id=offer, scenario=scenario,
            expected_result="خروجی مطابق معیار",
            actual_result="خروجی مطابق معیار", outcome="pass",
            evidence_ref=f"test-report:{scenario}",
            independent_review=independent,
        )


def test_business_schema_persists_and_audits_market_and_content(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    evidence = ops.add_market_evidence(
        problem="تولید محتوا", claim="نشانه تقاضای مشاهده‌شده",
        source_url="https://example.com/source", observed_at="2026-11-21",
        confidence=0.7,
    )
    draft = ops.create_content_draft(
        title="پیش‌نویس", body="متن آزمایشی",
        sources=["https://example.com/source"],
    )
    ops.set_content_qa(draft, "needs_review")
    assert evidence
    assert ops.counts()["market_evidence"] == 1
    assert ops.counts()["content_drafts"] == 1
    assert store.db.execute(
        "SELECT COUNT(*) FROM events WHERE event_type='content_draft.qa_updated'"
    ).fetchone()[0] == 1
    store.close()


def test_market_evidence_requires_traceable_public_url_and_valid_confidence(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    with pytest.raises(OperationsError, match="HTTP"):
        ops.add_market_evidence(
            problem="x", claim="y", source_url="not-a-url",
            observed_at="2026-11-21", confidence=0.5,
        )
    with pytest.raises(OperationsError, match="اطمینان"):
        ops.add_market_evidence(
            problem="x", claim="y", source_url="https://example.com",
            observed_at="2026-11-21", confidence=1.5,
        )
    store.close()


def test_offer_is_not_ready_until_all_required_scenarios_pass(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    segment, offer = make_offer(ops)
    ops.add_capability_test(
        offer_id=offer, scenario="normal", expected_result="A",
        actual_result="A", outcome="pass", evidence_ref="e1",
    )
    assert ops.list_records("service_offers")[0]["capability_status"] == "testing"
    pass_offer_tests(ops, offer)
    assert ops.list_records("service_offers")[0]["capability_status"] == "passed"
    assert ops.list_records("service_offers")[0]["status"] == "candidate"
    with pytest.raises(OperationsError, match="تصمیم صریح"):
        ops.decide_segment(segment, decision="selected")
    ops.decide_segment(segment, decision="selected", owner_confirmed=True)
    ops.approve_offer(offer, owner_confirmed=True)
    assert ops.list_records("service_offers")[0]["status"] == "ready"
    store.close()


def test_sensitive_offer_requires_independent_review_and_allows_retest(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    segment, offer = make_offer(ops, sensitive=True)
    pass_offer_tests(ops, offer, independent=False)
    assert ops.list_records("service_offers")[0]["capability_status"] == "testing"
    # A new independently reviewed result supersedes the prior scenario result for readiness.
    ops.add_capability_test(
        offer_id=offer, scenario="normal", expected_result="A",
        actual_result="A", outcome="pass", evidence_ref="independent:normal",
        independent_review=True,
    )
    ops.add_capability_test(
        offer_id=offer, scenario="incomplete", expected_result="B",
        actual_result="B", outcome="pass", evidence_ref="independent:incomplete",
        independent_review=True,
    )
    ops.add_capability_test(
        offer_id=offer, scenario="edge", expected_result="C",
        actual_result="C", outcome="pass", evidence_ref="independent:edge",
        independent_review=True,
    )
    assert ops.list_records("service_offers")[0]["capability_status"] == "passed"
    with pytest.raises(OperationsError, match="تصمیم صریح"):
        ops.approve_offer(offer, owner_confirmed=False)
    ops.decide_segment(segment, decision="selected", owner_confirmed=True)
    ops.approve_offer(offer, owner_confirmed=True)
    assert ops.list_records("service_offers")[0]["status"] == "ready"
    store.close()


def test_order_cannot_be_qualified_without_passed_capability_and_project_requires_customer_acceptance(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    segment, offer = make_offer(ops)
    lead = ops.create_lead(source="manual", need_summary="درخواست آزمایشی")
    order = ops.create_order(lead_id=lead, offer_id=offer, request_summary="سفارش آزمایشی")
    with pytest.raises(OperationsError, match="آزمون توان"):
        ops.assess_order(order, decision="qualified", reason="بررسی اولیه")
    pass_offer_tests(ops, offer)
    with pytest.raises(OperationsError, match="مالک آن را فعال"):
        ops.assess_order(order, decision="qualified", reason="دامنه در توان آزموده است")
    ops.decide_segment(segment, decision="selected", owner_confirmed=True)
    ops.approve_offer(offer, owner_confirmed=True)
    ops.assess_order(order, decision="qualified", reason="دامنه در توان آزموده است")
    assert ops.list_records("leads")[0]["status"] == "qualified"
    proposal = ops.create_proposal(
        order_id=order, amount_minor=250000, currency="IRR",
        scope="سه محتوای آزمایشی", delivery_window="۵ روز کاری",
    )
    ops.set_proposal_ready(proposal)
    with pytest.raises(OperationsError, match="مدرک پذیرش"):
        ops.record_customer_acceptance(order, "")
    ops.record_customer_acceptance(order, "owner-recorded-inbound-acceptance")
    project = ops.create_project(order_id=order, title="پروژه آزمایشی", scope="سه محتوا")
    task = ops.add_project_task(project_id=project, title="تهیه پیش‌نویس")
    with pytest.raises(OperationsError, match="تکمیل همه وظایف"):
        ops.record_qa(
            project_id=project, version="v1",
            criteria=[{"criterion":"صحت منابع","result":"pass"}],
            result="pass",
        )
    with pytest.raises(OperationsError, match="مرجع خروجی"):
        ops.update_project_task(task, status="done")
    ops.update_project_task(task, status="done", output_ref="artifact:content-draft-v1")
    with pytest.raises(OperationsError, match="وجود معیار ناموفق"):
        ops.record_qa(
            project_id=project, version="v1",
            criteria=[{"criterion":"صحت منابع","result":"fail"}],
            result="pass",
        )
    report = ops.record_qa(
        project_id=project, version="v1",
        criteria=[{"criterion":"صحت منابع","result":"pass"}],
        result="pass",
    )
    assert task and report
    assert ops.counts()["projects"] == 1
    assert ops.list_records("projects")[0]["status"] == "qa_passed"
    assert ops.list_records("leads")[0]["status"] == "converted"
    store.close()


def test_kpi_constraints_and_table_allowlist(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    with pytest.raises(OperationsError, match="ناسازگار"):
        ops.record_kpi(
            period_start="2026-11-01", period_end="2026-11-30",
            leads=2, qualified_leads=3,
        )
    with pytest.raises(OperationsError, match="جدول"):
        ops.list_records("settings; DROP TABLE tasks")
    snapshot = ops.record_kpi(
        period_start="2026-11-01", period_end="2026-11-30",
        audience=100, leads=5, qualified_leads=2,
    )
    assert snapshot
    store.close()


def test_existing_service_offer_table_migrates_owner_approval_flag(tmp_path: Path):
    store = Store(tmp_path / "legacy-ops.sqlite3")
    store.db.executescript("""
    CREATE TABLE service_offers (
        id TEXT PRIMARY KEY, title TEXT NOT NULL, segment_id TEXT,
        customer_outcome TEXT NOT NULL, scope TEXT NOT NULL,
        exclusions TEXT NOT NULL DEFAULT '', cost_notes TEXT NOT NULL DEFAULT '',
        sensitive INTEGER NOT NULL DEFAULT 0,
        capability_status TEXT NOT NULL DEFAULT 'untested',
        status TEXT NOT NULL DEFAULT 'candidate',
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL
    );
    """)
    ops = BusinessOperations(store)
    columns = {r["name"] for r in store.db.execute("PRAGMA table_info(service_offers)")}
    assert "owner_approved" in columns
    assert ops.counts()["service_offers"] == 0
    store.close()



def test_content_qa_requires_complete_checklist_and_passes_only_all_green(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    draft = ops.create_content_draft(
        title="محتوای آموزشی", body="متن مستند",
        sources=["https://example.com/primary-source"],
    )
    checks = {key: True for key in ops.CONTENT_QA_CHECKS}
    incomplete = dict(checks)
    incomplete.pop("platform_policy_checked")
    with pytest.raises(OperationsError, match="همه معیارهای الزامی"):
        ops.record_content_qa(draft, incomplete)
    with pytest.raises(OperationsError, match="چک‌لیست کامل"):
        ops.set_content_qa(draft, "passed")
    with pytest.raises(OperationsError, match="چک‌لیست کامل"):
        ops.set_content_qa(draft, "blocked")

    review_id = ops.record_content_qa(
        draft, checks, notes="همه موارد توسط بازبین بررسی شد"
    )
    record = next(x for x in ops.list_records("content_drafts") if x["id"] == draft)
    review = ops.list_content_qa_reviews(draft)[0]
    assert record["qa_status"] == "passed"
    assert review["id"] == review_id
    assert review["result"] == "passed"
    assert review["checks"] == checks
    assert ops.counts()["content_qa_reviews"] == 1
    store.close()


def test_content_qa_blocks_if_any_required_check_fails(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    draft = ops.create_content_draft(
        title="محتوای دارای نقص", body="متن آزمایشی"
    )
    checks = {key: True for key in ops.CONTENT_QA_CHECKS}
    checks["media_and_font_rights_cleared"] = False
    review_id = ops.record_content_qa(
        draft, checks, notes="مجوز موسیقی هنوز مشخص نیست"
    )
    record = next(x for x in ops.list_records("content_drafts") if x["id"] == draft)
    review = ops.list_content_qa_reviews(draft)[0]
    assert record["qa_status"] == "blocked"
    assert review["id"] == review_id
    assert review["result"] == "blocked"
    assert review["checks"]["media_and_font_rights_cleared"] is False
    store.close()


def test_w02_csv_import_is_versioned_idempotent_and_refreshable(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    path = tmp_path / "w02.csv"
    headers = [
        "index", "evidence_id", "date_observed", "market", "customer_group",
        "problem", "source_name", "source_url", "source_type", "evidence_summary",
        "signal_type", "payment_signal", "competitor_or_alternative", "confidence",
        "limitations", "follow_up",
    ]
    row = {
        "index": "0", "evidence_id": "E-TEST-001", "date_observed": "2026-11-21",
        "market": "Iran", "customer_group": "کسب‌وکار کوچک",
        "problem": "نیاز به ویدئوی آموزشی", "source_name": "منبع آزمایشی",
        "source_url": "https://example.com/project/1", "source_type": "صفحه پروژه",
        "evidence_summary": "بودجه و موعد در صفحه درج شده است.",
        "signal_type": "تقاضای پروژه", "payment_signal": "بودجه اعلامی؛ پرداخت تأیید نشده",
        "competitor_or_alternative": "تدوینگر ویدئو", "confidence": "متوسط",
        "limitations": "نمونه آزمایشی", "follow_up": "بررسی نمونه‌های بیشتر",
    }
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerow(row)

    assert ops.import_market_evidence_csv(path, version="0.3") == 1
    assert ops.counts()["market_evidence"] == 1
    assert ops.import_market_evidence_csv(path, version="0.3") == 0

    row["evidence_summary"] = "شرح به‌روزشده پروژه"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerow(row)
    assert ops.import_market_evidence_csv(path, version="0.3", force=True) == 1
    evidence = ops.list_records("market_evidence")[0]
    assert evidence["id"] == "E-TEST-001"
    assert evidence["claim"] == "شرح به‌روزشده پروژه"
    assert evidence["confidence"] == pytest.approx(0.65)
    assert "\n" in evidence["notes"]
    assert "\\n" not in evidence["notes"]
    assert ops.counts()["market_evidence"] == 1
    store.close()



def test_w02_repository_csv_imports_all_records_once(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    source = Path(__file__).resolve().parents[1] / "docs" / "reference" / "W02_Market_Evidence.csv"
    assert source.is_file()
    imported = ops.import_market_evidence_csv(source, version="w02-0.3")
    assert imported == 63
    assert ops.counts()["market_evidence"] == 63
    assert ops.import_market_evidence_csv(source, version="w02-0.3") == 0
    assert store.get_setting("w02_evidence_version") == "w02-0.3"
    store.close()


def test_w02_import_rejects_bad_row_without_partial_commit(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    path = tmp_path / "bad-w02.csv"
    headers = [
        "evidence_id", "date_observed", "market", "customer_group", "problem",
        "source_name", "source_url", "source_type", "evidence_summary",
        "signal_type", "payment_signal", "competitor_or_alternative",
        "confidence", "limitations", "follow_up",
    ]
    rows = [
        {
            "evidence_id": "E-TEST-001", "date_observed": "2026-11-21",
            "market": "Iran", "customer_group": "کسب‌وکار", "problem": "نیاز اول",
            "source_name": "منبع", "source_url": "https://example.com/1",
            "source_type": "صفحه پروژه", "evidence_summary": "شاهد اول",
            "signal_type": "تقاضا", "payment_signal": "نامشخص",
            "competitor_or_alternative": "جایگزین", "confidence": "متوسط",
            "limitations": "محدودیت", "follow_up": "پیگیری",
        },
        {
            "evidence_id": "E-TEST-002", "date_observed": "2026-11-21",
            "market": "Iran", "customer_group": "کسب‌وکار", "problem": "نیاز دوم",
            "source_name": "منبع", "source_url": "invalid-url",
            "source_type": "صفحه پروژه", "evidence_summary": "شاهد دوم",
            "signal_type": "تقاضا", "payment_signal": "نامشخص",
            "competitor_or_alternative": "جایگزین", "confidence": "کم",
            "limitations": "محدودیت", "follow_up": "پیگیری",
        },
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(OperationsError, match="ردیف 3"):
        ops.import_market_evidence_csv(path, version="bad")
    assert ops.counts()["market_evidence"] == 0
    assert store.get_setting("w02_evidence_version") == ""
    store.close()


def test_repository_w02_csv_imports_all_reference_records(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    csv_path = Path(__file__).resolve().parents[1] / "docs" / "reference" / "W02_Market_Evidence.csv"

    imported = ops.import_market_evidence_csv(csv_path, version="0.3")
    assert imported == 63
    records = ops.list_records("market_evidence")
    assert len(records) == 63
    ids = {record["id"] for record in records}
    assert ids == {f"E-{number:03d}" for number in range(1, 64)}
    assert all(record["source_url"].startswith(("http://", "https://")) for record in records)
    assert all(0 <= record["confidence"] <= 1 for record in records)
    store.close()



def test_content_library_lists_drafts_and_preserves_hashed_revision_history(tmp_path: Path):
    import hashlib

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="پست اول", body="متن نسخه اول",
        sources=["https://example.com/a", "https://example.com/a"],
    )
    assert ops.get_content_draft(draft_id)["sources"] == ["https://example.com/a"]
    assert ops.list_content_drafts()[0]["id"] == draft_id
    ops.record_content_qa(
        draft_id, {key: True for key in ops.CONTENT_QA_CHECKS}
    )
    assert ops.get_content_draft(draft_id)["qa_status"] == "passed"

    revision = ops.update_content_draft(
        draft_id, title="پست بازنگری‌شده", body="متن نسخه دوم",
        sources=["https://example.com/b"],
    )
    current = ops.get_content_draft(draft_id)
    history = ops.list_content_revisions(draft_id)
    assert revision == 1
    assert current["title"] == "پست بازنگری‌شده"
    assert current["body"] == "متن نسخه دوم"
    assert current["qa_status"] == "draft"
    assert history[0]["body"] == "متن نسخه اول"
    assert history[0]["body_sha256"] == hashlib.sha256("متن نسخه اول".encode()).hexdigest()
    assert history[0]["sources"] == ["https://example.com/a"]
    with pytest.raises(OperationsError, match="عنوان محتوا"):
        ops.update_content_draft(draft_id, title=" ", body="متن")
    assert len(ops.list_content_revisions(draft_id)) == 1
    store.close()


def test_editorial_calendar_requires_complete_qa_owner_confirmation_and_timezone(tmp_path: Path):
    from datetime import datetime, timedelta

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(title="پست زمان‌بندی", body="متن")
    future = (datetime.now().astimezone() + timedelta(days=2)).isoformat(timespec="minutes")

    with pytest.raises(OperationsError, match="QA کامل"):
        ops.plan_content_publication(draft_id, future, owner_confirmed=True)
    checks = {key: True for key in ops.CONTENT_QA_CHECKS}
    ops.record_content_qa(draft_id, checks)
    with pytest.raises(OperationsError, match="تأیید صریح"):
        ops.plan_content_publication(draft_id, future)
    with pytest.raises(OperationsError, match="منطقه زمانی"):
        ops.plan_content_publication(draft_id, "2030-01-01T10:00", owner_confirmed=True)
    with pytest.raises(OperationsError, match="آینده"):
        ops.plan_content_publication(
            draft_id, "2000-01-01T10:00+00:00", owner_confirmed=True
        )

    schedule_id = ops.plan_content_publication(
        draft_id, future, owner_confirmed=True
    )
    rows = ops.list_content_calendar()
    assert len(rows) == 1
    assert rows[0]["id"] == schedule_id
    assert rows[0]["status"] == "planned"
    assert rows[0]["owner_approved"] == 1
    ops.cancel_content_schedule(schedule_id)
    assert ops.list_content_calendar() == []
    assert ops.list_content_calendar(include_cancelled=True)[0]["status"] == "cancelled"
    store.close()


def test_blocked_content_qa_cannot_be_added_to_calendar(tmp_path: Path):
    from datetime import datetime, timedelta

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(title="پست نامعتبر", body="متن")
    checks = {key: True for key in ops.CONTENT_QA_CHECKS}
    checks["facts_and_numbers_checked"] = False
    ops.record_content_qa(draft_id, checks)
    future = (datetime.now().astimezone() + timedelta(days=1)).isoformat(timespec="minutes")
    with pytest.raises(OperationsError, match="QA کامل"):
        ops.plan_content_publication(draft_id, future, owner_confirmed=True)
    store.close()



def test_editing_or_blocking_qa_cancels_existing_calendar_entries(tmp_path: Path):
    from datetime import datetime, timedelta

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(title="پست زمان‌بندی‌شده", body="نسخه اول")
    checks = {key: True for key in ops.CONTENT_QA_CHECKS}
    ops.record_content_qa(draft_id, checks)
    future = (datetime.now().astimezone() + timedelta(days=3)).isoformat(timespec="minutes")
    schedule_id = ops.plan_content_publication(
        draft_id, future, owner_confirmed=True
    )
    ops.update_content_draft(draft_id, title="نسخه اصلاحی", body="نسخه دوم")
    assert ops.get_content_draft(draft_id)["qa_status"] == "draft"
    assert ops.list_content_calendar() == []
    assert ops.list_content_calendar(include_cancelled=True)[0]["id"] == schedule_id

    ops.record_content_qa(draft_id, checks)
    second_time = (datetime.now().astimezone() + timedelta(days=4)).isoformat(timespec="minutes")
    second_id = ops.plan_content_publication(
        draft_id, second_time, owner_confirmed=True
    )
    blocked = dict(checks)
    blocked["privacy_and_consent_checked"] = False
    ops.record_content_qa(draft_id, blocked)
    assert ops.list_content_calendar() == []
    assert {item["id"] for item in ops.list_content_calendar(include_cancelled=True)} == {
        schedule_id, second_id
    }
    store.close()



def test_channel_profile_persists_and_builds_reusable_content_brief(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    defaults = ops.get_channel_profile()
    assert defaults["channel_name"] == "ویترین خلاق"
    assert defaults["channel_description"] == ""
    assert defaults["public_channel_username"] == "vitrin_Ai"
    assert "بازار هدف اصلی ایران" in defaults["audience"]
    assert "مشتریان دارای نیاز و توان پرداخت" in defaults["audience"]
    assert "متخصص و قابل اعتماد" in defaults["brand_voice"]
    assert "کاراکتر ثابت جذاب مطلوب است" in defaults["brand_voice"]
    assert "نمونه‌کار واقعی" in defaults["content_pillars"]
    assert "این فعلاً توسط کارفرما نبوده و خودمون فرضی ساختیم" in defaults["content_pillars"]
    assert "وعده درآمد تضمینی" in defaults["forbidden_topics"]
    assert "نمایش نتیجه/نمونه‌کار" in defaults["format_preferences"]
    assert "مسئله مشتری" in defaults["format_preferences"]
    assert "نمونه رایگان قابل دانلود" in defaults["format_preferences"]
    assert "مقایسه روش سنتی با AI" in defaults["format_preferences"]
    assert defaults["default_cta"] == ""
    brief = ops.channel_profile_brief()
    assert "ویترین خلاق" in brief
    assert "این فعلاً توسط کارفرما نبوده و خودمون فرضی ساختیم" in brief
    assert "نمایش نتیجه/نمونه‌کار" in brief
    assert "بدون اغراق" not in brief
    profile = {key: "" for key in ops.CHANNEL_PROFILE_FIELDS}
    profile.update({
        "channel_name": "ویترین آموزشی",
        "channel_description": "ویترین؛ کاربردهای هوش مصنوعی برای کسب‌وکارها",
        "audience": "مدیران کسب‌وکارهای کوچک فارسی‌زبان",
        "brand_voice": "حرفه‌ای، روشن و صمیمی؛ بدون اغراق",
        "content_pillars": "آموزش، تجربه عملی، معرفی ابزار",
        "forbidden_topics": "وعده قطعی درآمد و آمار بدون منبع",
        "default_cta": "برای دریافت راهنما دنبال کنید",
        "format_preferences": "پست کوتاه، تیتر روشن، پاراگراف‌بندی مناسب موبایل",
    })
    ops.save_channel_profile(profile)
    loaded = ops.get_channel_profile()
    assert loaded == profile
    brief = ops.channel_profile_brief()
    assert "معرفی فعلی کانال" in brief
    assert "ویترین؛ کاربردهای هوش مصنوعی برای کسب‌وکارها" in brief
    assert "مخاطبان هدف" in brief
    assert "بدون اغراق" in brief
    assert "وعده قطعی درآمد" in brief
    assert store.db.execute(
        "SELECT COUNT(*) FROM events WHERE event_type='channel_profile.updated'"
    ).fetchone()[0] == 1
    store.close()


def test_channel_profile_rejects_missing_fields_and_oversized_values(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    with pytest.raises(OperationsError, match="همه فیلدهای"):
        ops.save_channel_profile({"channel_name": "فقط نام"})
    profile = {key: "" for key in ops.CHANNEL_PROFILE_FIELDS}
    profile["brand_voice"] = "x" * 2501
    with pytest.raises(OperationsError, match="بیش از حد مجاز"):
        ops.save_channel_profile(profile)
    store.close()


def test_channel_profile_rejects_noncanonical_public_username_whitespace(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    profile = {key: "" for key in ops.CHANNEL_PROFILE_FIELDS}
    profile["public_channel_username"] = " sample_channel "
    with pytest.raises(OperationsError, match="فاصله ابتدا یا انتها"):
        ops.save_channel_profile(profile)
    assert ops.get_channel_profile()["public_channel_username"] == "vitrin_Ai"
    store.close()


def test_channel_profile_upgrades_only_untouched_legacy_defaults(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    legacy = {
        "channel_name": "ویترین خلاق",
        "public_channel_username": "vitrin_Ai",
        "audience": (
            "اولویت جذب مشتریان دارای نیاز و توان پرداخت؛ صاحبان کسب‌وکار و مدیران "
            "مخاطب اصلی‌اند؛ علاقه‌مندان AI، دانشجویان و کاربران عمومی نیز مخاطبان بالقوه‌اند."
        ),
        "brand_voice": (
            "صمیمی، محاوره‌ای و آموزشی؛ در عین حال متخصص و قابل اعتماد، خلاق و جذاب، "
            "با طنز ملایم متناسب با موضوع. نزدیک به سبک اکسلی‌ها از نظر صمیمیت و آموزش، "
            "اما با هویت مستقل ویترین و بدون نام شخصی."
        ),
        "content_pillars": (
            "هوش مصنوعی و ابزارهای جدید؛ خدمات قابل سفارش؛ نمونه‌کار واقعی؛ "
            "نمونه‌های فرضی فقط با برچسب روشن؛ محصولات دیجیتال قابل‌فروش؛ "
            "آموزش و ترفند کاربردی؛ اخبار مهم AI؛ ایده‌های درآمدزایی و کاربرد AI در کسب‌وکار."
        ),
        "forbidden_topics": (
            "تبلیغات اغراق‌آمیز و وعده درآمد تضمینی؛ مطالب سیاسی و حاشیه‌ای؛ "
            "ابزارهای مشکوک یا ناامن؛ کپی بدون رعایت حقوق اثر؛ ادعاهای مهم بدون راستی‌آزمایی؛ "
            "معرفی قابلیت آزمایش‌نشده به‌عنوان قطعی."
        ),
        "default_cta": "",
        "format_preferences": "",
    }
    store.set_setting("channel_profile", json.dumps(legacy, ensure_ascii=False))
    upgraded = ops.get_channel_profile()
    assert "بازار هدف اصلی ایران" in upgraded["audience"]
    assert "این فعلاً توسط کارفرما نبوده و خودمون فرضی ساختیم" in upgraded["content_pillars"]
    assert "نمایش نتیجه/نمونه‌کار" in upgraded["format_preferences"]
    assert upgraded["default_cta"] == ""

    legacy["audience"] = "مخاطب سفارشی مالک"
    legacy["format_preferences"] = "قالب سفارشی مالک"
    store.set_setting("channel_profile", json.dumps(legacy, ensure_ascii=False))
    customized = ops.get_channel_profile()
    assert customized["audience"] == "مخاطب سفارشی مالک"
    assert customized["format_preferences"] == "قالب سفارشی مالک"
    store.close()



def test_hypothetical_sample_cannot_pass_qa_without_exact_disclosure(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="نمونه‌کار", body="نمونه‌کار فرضی برای نمایش توانایی ابزار"
    )
    checks = {key: True for key in ops.CONTENT_QA_CHECKS}

    with pytest.raises(OperationsError, match="عیناً شامل عبارت"):
        ops.record_content_qa(draft_id, checks)
    assert ops.get_content_draft(draft_id)["qa_status"] == "draft"

    body = (
        "نمونه‌کار فرضی برای نمایش توانایی ابزار. "
        "این فعلا توسط کارفرما نبوده و خودمون فرضی ساختیم."
    )
    ops.update_content_draft(draft_id, title="نمونه‌کار", body=body)
    ops.record_content_qa(draft_id, checks)
    assert ops.get_content_draft(draft_id)["qa_status"] == "passed"
    store.close()


def test_hypothetical_visual_brief_requires_disclosure_in_published_body(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="معرفی ابزار", body="معرفی کاربرد ابزار برای کسب‌وکارها",
        visual_brief="تصویر یک نمونه‌کار فرضی برای نمایش نتیجه",
    )
    with pytest.raises(OperationsError, match="بریف رسانه"):
        ops.validate_content_disclosure(draft_id)
    store.close()


def test_legacy_passed_qa_cannot_schedule_undisclosed_hypothetical_sample(tmp_path: Path):
    from datetime import datetime, timedelta

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="نمونه", body="سناریوی فرضی برای یک کسب‌وکار"
    )
    ops.db.execute("UPDATE content_drafts SET qa_status='passed' WHERE id=?", (draft_id,))
    ops.db.commit()
    future = (datetime.now().astimezone() + timedelta(days=2)).isoformat(timespec="minutes")

    with pytest.raises(OperationsError, match="عیناً شامل عبارت"):
        ops.plan_content_publication(draft_id, future, owner_confirmed=True)

    store.close()



def test_claim_review_digest_is_invalidated_by_any_publication_content_edit(tmp_path: Path):
    from datetime import datetime, timedelta

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="عنوان بررسی‌شده",
        body="متن بررسی‌شده",
        sources=["https://example.com/reviewed"],
        visual_brief="تصویر بدون ادعای factual",
        claim_reviewed=True,
    )
    draft = ops.get_content_draft(draft_id)
    assert draft["claim_review_required"] == 1
    assert len(draft["claim_review_sha256"]) == 64
    ops.validate_content_claim_review(draft_id)

    ops.record_content_qa(
        draft_id, {key: True for key in ops.CONTENT_QA_CHECKS}
    )
    ops.update_content_draft(
        draft_id,
        title="عنوان بررسی‌شده",
        body="متن بررسی‌شده",
        sources=["https://example.com/reviewed"],
        visual_brief="تصویر با ادعای factual جدید درباره فروش",
    )
    assert ops.get_content_draft(draft_id)["qa_status"] == "draft"
    with pytest.raises(OperationsError, match="پس از بازبینی ادعاها تغییر کرده است"):
        ops.validate_content_claim_review(draft_id)

    # Even if the ordinary owner checklist is later marked passed, the
    # machine-reviewed evidence snapshot remains stale and blocks scheduling.
    ops.record_content_qa(
        draft_id, {key: True for key in ops.CONTENT_QA_CHECKS}
    )
    future = (
        datetime.now().astimezone() + timedelta(days=2)
    ).isoformat(timespec="minutes")
    with pytest.raises(OperationsError, match="پس از بازبینی ادعاها تغییر کرده است"):
        ops.plan_content_publication(draft_id, future, owner_confirmed=True)
    store.close()


def test_manual_drafts_without_machine_claim_review_keep_existing_workflow(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="پیش‌نویس دستی", body="متن دستی بدون ارجاع factual"
    )
    assert ops.get_content_draft(draft_id)["claim_review_required"] == 0
    ops.validate_content_claim_review(draft_id)
    store.close()



@pytest.mark.parametrize(
    ("changed_title", "changed_sources"),
    [
        ("عنوان تازه با ادعای جدید", ["https://example.com/reviewed"]),
        ("عنوان بررسی‌شده", ["https://example.com/another-source"]),
    ],
)
def test_claim_review_digest_covers_title_and_source_registration(
    tmp_path: Path, changed_title: str, changed_sources: list[str]
):
    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="عنوان بررسی‌شده",
        body="متن بررسی‌شده",
        sources=["https://example.com/reviewed"],
        claim_reviewed=True,
    )
    ops.update_content_draft(
        draft_id,
        title=changed_title,
        body="متن بررسی‌شده",
        sources=changed_sources,
    )
    with pytest.raises(OperationsError, match="پس از بازبینی ادعاها تغییر کرده است"):
        ops.validate_content_claim_review(draft_id)
    store.close()



def test_legacy_content_draft_table_migrates_claim_review_columns():
    import sqlite3
    from types import SimpleNamespace

    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute(
        """CREATE TABLE content_drafts (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            channel TEXT NOT NULL DEFAULT 'eitaa',
            sources_json TEXT NOT NULL DEFAULT '[]',
            qa_status TEXT NOT NULL DEFAULT 'draft',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )"""
    )

    BusinessOperations(SimpleNamespace(db=connection))

    columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(content_drafts)")
    }
    assert {
        "visual_brief",
        "claim_review_required",
        "claim_review_sha256",
    }.issubset(columns)
    legacy_defaults = connection.execute(
        "SELECT claim_review_required,claim_review_sha256 FROM content_drafts"
    ).fetchall()
    assert legacy_defaults == []
    connection.close()


def test_content_publication_review_digest_binds_owner_visible_draft_and_assets():
    from vitrin_ai.operations import BusinessOperations

    draft = {
        "id": "draft-1", "title": "عنوان", "body": "متن", "channel": "eitaa",
        "sources": ["https://example.com/source"], "visual_brief": "تصویر",
        "qa_status": "needs_review", "claim_review_required": 1,
        "claim_review_sha256": "a" * 64,
    }
    assets = [{
        "id": "asset-1", "name": "cover.png", "mime_type": "image/png",
        "size_bytes": 123, "sha256": "b" * 64,
        "stored_path": "C:/private/internal/path",
    }]
    original = BusinessOperations.content_publication_review_digest(draft, assets)

    assert BusinessOperations.content_publication_review_digest(draft, list(reversed(assets))) == original
    assert BusinessOperations.content_publication_review_digest(
        dict(draft, body="متن تغییرکرده"), assets
    ) != original
    assert BusinessOperations.content_publication_review_digest(
        draft, [dict(assets[0], sha256="c" * 64)]
    ) != original
    assert BusinessOperations.content_publication_review_digest(
        draft, [dict(assets[0], name="other.png")]
    ) != original


def test_schedule_rejects_owner_review_snapshot_mismatch_inside_transaction(tmp_path: Path):
    from datetime import datetime, timedelta
    from vitrin_ai.operations import OperationsError

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="عنوان بازبینی‌شده", body="متن بازبینی‌شده", claim_reviewed=True
    )
    scheduled_at = (datetime.now().astimezone() + timedelta(hours=1)).isoformat()
    with pytest.raises(OperationsError, match="نسخه پیش‌نویس یا رسانه‌ها"):
        ops.plan_content_publication(
            draft_id, scheduled_at, owner_confirmed=True,
            expected_review_digest="0" * 64,
        )
    assert ops.list_content_calendar() == []
    store.close()


def test_non_eitaa_draft_cannot_be_scheduled_to_eitaa(tmp_path: Path):
    from datetime import datetime, timedelta
    from vitrin_ai.operations import OperationsError

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="محتوای کانال دیگر", body="متن", channel="telegram"
    )
    ops.record_content_qa(
        draft_id, {key: True for key in ops.CONTENT_QA_CHECKS}
    )
    scheduled_at = (datetime.now().astimezone() + timedelta(hours=1)).isoformat()
    with pytest.raises(OperationsError, match="برای کانال ایتا ثبت نشده"):
        ops.plan_content_publication(
            draft_id, scheduled_at, owner_confirmed=True, destination="my_channel"
        )
    assert ops.list_content_calendar() == []
    store.close()


def test_scheduled_publication_cannot_run_when_owner_approval_flag_is_missing(tmp_path: Path):
    from datetime import datetime, timedelta

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(title="زمان‌بندی بدون مجوز", body="متن")
    ops.record_content_qa(
        draft_id, {key: True for key in ops.CONTENT_QA_CHECKS}
    )
    scheduled = (datetime.now().astimezone() + timedelta(minutes=2)).isoformat(timespec="minutes")
    schedule_id = ops.plan_content_publication(
        draft_id, scheduled, owner_confirmed=True, destination="my_channel"
    )
    ops.db.execute(
        "UPDATE content_calendar SET owner_approved=0 WHERE id=?",
        (schedule_id,),
    )
    ops.db.commit()

    due_time = datetime.fromisoformat(scheduled) + timedelta(seconds=1)
    assert ops.list_due_content_calendar(now=due_time) == []
    assert ops.begin_scheduled_publication(schedule_id) is False
    item = ops.get_content_calendar_item(schedule_id)
    assert item is not None
    assert item["publication_state"] == "ready"
    assert item["owner_approved"] == 0
    store.close()


def test_ai_preflighted_draft_needs_only_final_owner_approval_for_schedule(tmp_path: Path):
    from datetime import datetime, timedelta

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="پست بازبینی‌شده",
        body="متن نهایی با ادعاهای دارای شواهد ثبت‌شده",
        sources=["https://example.com/evidence"],
        claim_reviewed=True,
    )
    draft = ops.get_content_draft(draft_id)
    assert draft["qa_status"] == "needs_review"
    assert draft["claim_review_required"] == 1
    assert ops.content_is_ready_for_owner_approval(draft) is True

    scheduled = (
        datetime.now().astimezone() + timedelta(minutes=3)
    ).isoformat(timespec="minutes")
    schedule_id = ops.plan_content_publication(
        draft_id, scheduled, owner_confirmed=True, destination="my_channel"
    )
    item = ops.get_content_calendar_item(schedule_id)
    assert item is not None
    assert item["owner_approved"] == 1
    assert item["publication_state"] == "ready"
    assert item["claim_review_required"] == 1
    due_items = ops.list_due_content_calendar(
        now=datetime.fromisoformat(scheduled) + timedelta(seconds=1)
    )
    assert len(due_items) == 1
    assert due_items[0]["claim_review_required"] == 1
    store.close()


def test_manual_draft_still_requires_qa_before_final_owner_approval(tmp_path: Path):
    from datetime import datetime, timedelta

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="پیش‌نویس دستی", body="متن دستی بدون بازبینی شواهد"
    )
    draft = ops.get_content_draft(draft_id)
    assert draft["qa_status"] == "draft"
    assert ops.content_is_ready_for_owner_approval(draft) is False
    ops.set_content_qa(draft_id, "needs_review")
    draft = ops.get_content_draft(draft_id)
    assert draft["qa_status"] == "needs_review"
    assert draft["claim_review_required"] == 0
    assert ops.content_is_ready_for_owner_approval(draft) is False
    scheduled = (
        datetime.now().astimezone() + timedelta(minutes=3)
    ).isoformat(timespec="minutes")
    with pytest.raises(OperationsError, match="بازبینی خودکار ادعاها"):
        ops.plan_content_publication(
            draft_id, scheduled, owner_confirmed=True, destination="my_channel"
        )
    store.close()


def test_media_change_keeps_ai_preflighted_draft_at_final_owner_review(tmp_path: Path):
    import io
    from PIL import Image

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="پست تصویری", body="متن پست تصویری",
        claim_reviewed=True,
    )
    source = tmp_path / "cover.png"
    image = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(image, format="PNG")
    source.write_bytes(image.getvalue())

    ops.add_content_asset(draft_id, source)
    draft = ops.get_content_draft(draft_id)
    assert draft["qa_status"] == "needs_review"
    assert ops.content_is_ready_for_owner_approval(draft) is True
    store.close()


def test_media_change_does_not_clear_an_explicit_qa_block(tmp_path: Path):
    import io
    from PIL import Image

    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="پست مسدودشده", body="متن مسدودشده", claim_reviewed=True
    )
    checks = {key: True for key in ops.CONTENT_QA_CHECKS}
    checks["media_and_font_rights_cleared"] = False
    ops.record_content_qa(draft_id, checks, notes="ریسک حقوق رسانه حل نشده است.")
    source = tmp_path / "blocked-cover.png"
    image = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(image, format="PNG")
    source.write_bytes(image.getvalue())

    ops.add_content_asset(draft_id, source)
    draft = ops.get_content_draft(draft_id)
    assert draft["qa_status"] == "blocked"
    assert ops.content_is_ready_for_owner_approval(draft) is False
    store.close()


def test_set_content_qa_cannot_reset_an_explicit_block(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    draft_id = ops.create_content_draft(
        title="پست مسدودشده", body="متن نیازمند اصلاح"
    )
    checks = {key: True for key in ops.CONTENT_QA_CHECKS}
    checks["media_and_font_rights_cleared"] = False
    ops.record_content_qa(draft_id, checks, notes="حقوق رسانه تأیید نشده است.")
    draft = ops.get_content_draft(draft_id)
    assert draft["qa_status"] == "blocked"
    with pytest.raises(OperationsError, match="چک‌لیست کامل و موفق"):
        ops.set_content_qa(draft_id, "needs_review")
    assert ops.get_content_draft(draft_id)["qa_status"] == "blocked"
    store.close()
