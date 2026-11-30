from pathlib import Path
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
    cancelled_item = ops.list_content_calendar(include_cancelled=True)[0]
    assert cancelled_item["status"] == "cancelled"
    assert cancelled_item["publication_state"] == "cancelled"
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
    first_cancelled = ops.list_content_calendar(include_cancelled=True)[0]
    assert first_cancelled["id"] == schedule_id
    assert first_cancelled["publication_state"] == "cancelled"

    ops.record_content_qa(draft_id, checks)
    second_time = (datetime.now().astimezone() + timedelta(days=4)).isoformat(timespec="minutes")
    second_id = ops.plan_content_publication(
        draft_id, second_time, owner_confirmed=True
    )
    blocked = dict(checks)
    blocked["privacy_and_consent_checked"] = False
    ops.record_content_qa(draft_id, blocked)
    assert ops.list_content_calendar() == []
    cancelled_items = ops.list_content_calendar(include_cancelled=True)
    assert {item["id"] for item in cancelled_items} == {schedule_id, second_id}
    assert all(item["publication_state"] == "cancelled" for item in cancelled_items)
    store.close()



def test_channel_profile_persists_and_builds_reusable_content_brief(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    assert ops.channel_profile_brief() == ""
    profile = {key: "" for key in ops.CHANNEL_PROFILE_FIELDS}
    profile.update({
        "channel_name": "ویترین آموزشی",
        "public_channel_username": "@vitrin_channel",
        "audience": "مدیران کسب‌وکارهای کوچک فارسی‌زبان",
        "brand_voice": "حرفه‌ای، روشن و صمیمی؛ بدون اغراق",
        "content_pillars": "آموزش، تجربه عملی، معرفی ابزار",
        "forbidden_topics": "وعده قطعی درآمد و آمار بدون منبع",
        "default_cta": "برای دریافت راهنما دنبال کنید",
        "format_preferences": "پست کوتاه، تیتر روشن، پاراگراف‌بندی مناسب موبایل",
    })
    ops.save_channel_profile(profile)
    loaded = ops.get_channel_profile()
    assert loaded == {**profile, "public_channel_username": "vitrin_channel"}
    brief = ops.channel_profile_brief()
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


def test_content_assets_persist_add_and_delete_across_database_reopen(tmp_path, monkeypatch):
    from vitrin_ai import operations as operations_module

    monkeypatch.setattr(
        operations_module, "app_data_dir", lambda: tmp_path / "vitrin-data"
    )
    database = tmp_path / "assets.sqlite3"
    source = tmp_path / "approved-cover.png"
    source.write_bytes(b"test-image-bytes")

    store = Store(database)
    ops = BusinessOperations(store)
    draft_id = ops.create_content_draft(title="پست رسانه‌ای", body="متن")
    asset_id = ops.add_content_asset(draft_id, source)
    stored = ops.list_content_assets(draft_id)
    assert len(stored) == 1
    assert stored[0]["id"] == asset_id
    assert ops.verify_content_asset(stored[0])
    stored_path = Path(stored[0]["stored_path"])
    store.close()

    reopened = Store(database)
    reopened_ops = BusinessOperations(reopened)
    persisted = reopened_ops.list_content_assets(draft_id)
    assert len(persisted) == 1
    assert persisted[0]["id"] == asset_id
    assert reopened_ops.verify_content_asset(persisted[0])

    reopened_ops.delete_content_asset(asset_id)
    assert reopened_ops.list_content_assets(draft_id) == []
    assert not stored_path.exists()
    reopened.close()

    final_store = Store(database)
    final_ops = BusinessOperations(final_store)
    assert final_ops.list_content_assets(draft_id) == []
    final_store.close()


def test_adding_media_invalidates_an_already_planned_publication(tmp_path, monkeypatch):
    from datetime import datetime, timedelta
    from vitrin_ai import operations as operations_module

    monkeypatch.setattr(
        operations_module, "app_data_dir", lambda: tmp_path / "vitrin-data"
    )
    store = Store(tmp_path / "media-schedule.sqlite3")
    ops = BusinessOperations(store)
    draft_id = ops.create_content_draft(title="پست با رسانه", body="متن تأییدشده")
    first = tmp_path / "first.png"
    second = tmp_path / "second.png"
    first.write_bytes(b"first-image")
    second.write_bytes(b"second-image")
    ops.add_content_asset(draft_id, first)
    ops.record_content_qa(
        draft_id, {key: True for key in ops.CONTENT_QA_CHECKS}
    )
    scheduled_at = (
        datetime.now().astimezone() + timedelta(days=2)
    ).isoformat(timespec="minutes")
    schedule_id = ops.plan_content_publication(
        draft_id, scheduled_at, owner_confirmed=True
    )
    assert ops.get_content_calendar_item(schedule_id)["status"] == "planned"

    ops.add_content_asset(draft_id, second)
    item = ops.get_content_calendar_item(schedule_id)
    assert item["status"] == "cancelled"
    assert item["publication_state"] == "cancelled"
    assert len(ops.list_content_assets(draft_id)) == 2
    updated_draft = ops.get_content_draft(draft_id)
    assert updated_draft["qa_status"] == "needs_review"
    assert updated_draft["qa_score"] == 0
    store.close()


def test_content_asset_filesystem_changes_roll_back_with_sqlite_failures(tmp_path, monkeypatch):
    from vitrin_ai import operations as operations_module

    monkeypatch.setattr(
        operations_module, "app_data_dir", lambda: tmp_path / "transactional-assets"
    )
    store = Store(tmp_path / "transactional-assets.sqlite3")
    ops = BusinessOperations(store)
    draft_id = ops.create_content_draft(title="رسانه آزمایشی", body="متن")
    source = tmp_path / "cover.png"
    source.write_bytes(b"transactional-image")

    store.db.execute(
        """CREATE TRIGGER reject_asset_insert BEFORE INSERT ON content_assets
           BEGIN SELECT RAISE(ABORT, 'forced insert failure'); END"""
    )
    with pytest.raises(OperationsError, match="ثبت رسانه"):
        ops.add_content_asset(draft_id, source)
    assert ops.list_content_assets(draft_id) == []
    asset_dir = tmp_path / "transactional-assets" / "content-assets" / draft_id
    assert not asset_dir.exists() or list(asset_dir.iterdir()) == []
    store.db.execute("DROP TRIGGER reject_asset_insert")

    asset_id = ops.add_content_asset(draft_id, source)
    asset = ops.list_content_assets(draft_id)[0]
    stored_path = Path(asset["stored_path"])
    assert stored_path.is_file()

    store.db.execute(
        """CREATE TRIGGER reject_asset_delete BEFORE DELETE ON content_assets
           BEGIN SELECT RAISE(ABORT, 'forced delete failure'); END"""
    )
    with pytest.raises(OperationsError, match="حذف رسانه"):
        ops.delete_content_asset(asset_id)
    persisted = ops.list_content_assets(draft_id)
    assert len(persisted) == 1
    assert persisted[0]["id"] == asset_id
    assert stored_path.is_file()
    assert ops.verify_content_asset(persisted[0])
    assert not list(stored_path.parent.glob("*.deleting"))
    store.close()


def test_asset_and_schedule_invalidation_commit_as_one_transaction(tmp_path, monkeypatch):
    from datetime import datetime, timedelta
    from vitrin_ai import operations as operations_module

    monkeypatch.setattr(
        operations_module, "app_data_dir", lambda: tmp_path / "atomic-assets"
    )
    store = Store(tmp_path / "atomic-assets.sqlite3")
    ops = BusinessOperations(store)
    draft_id = ops.create_content_draft(title="پست", body="متن")
    ops.record_content_qa(
        draft_id, {key: True for key in ops.CONTENT_QA_CHECKS}
    )
    scheduled_at = (
        datetime.now().astimezone() + timedelta(days=2)
    ).isoformat(timespec="minutes")
    schedule_id = ops.plan_content_publication(
        draft_id, scheduled_at, owner_confirmed=True
    )
    source = tmp_path / "atomic.png"
    source.write_bytes(b"atomic-image")

    store.db.execute(
        """CREATE TRIGGER reject_schedule_invalidation BEFORE UPDATE ON content_calendar
           WHEN OLD.id = '""" + schedule_id + """'
           BEGIN SELECT RAISE(ABORT, 'forced invalidation failure'); END"""
    )
    with pytest.raises(OperationsError, match="ثبت رسانه"):
        ops.add_content_asset(draft_id, source)
    assert ops.list_content_assets(draft_id) == []
    assert ops.get_content_calendar_item(schedule_id)["status"] == "planned"
    assert ops.get_content_draft(draft_id)["qa_status"] == "passed"
    assert store.db.execute(
        "SELECT COUNT(*) FROM events WHERE event_type='content_asset.added'"
    ).fetchone()[0] == 0
    asset_dir = tmp_path / "atomic-assets" / "content-assets" / draft_id
    assert not asset_dir.exists() or list(asset_dir.iterdir()) == []
    store.close()


def test_media_import_stream_enforces_size_limit_even_if_file_grows_after_stat(
    tmp_path, monkeypatch
):
    import io
    from vitrin_ai import operations as operations_module

    monkeypatch.setattr(
        operations_module, "app_data_dir", lambda: tmp_path / "bounded-assets"
    )
    store = Store(tmp_path / "bounded-assets.sqlite3")
    ops = BusinessOperations(store)
    draft_id = ops.create_content_draft(title="رسانه", body="متن")
    source = tmp_path / "growing.png"
    source.write_bytes(b"x")
    original_open = Path.open

    def growing_open(path, *args, **kwargs):
        if path == source and args and args[0] == "rb":
            return io.BytesIO(b"x" * (20 * 1024 * 1024 + 1))
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", growing_open)
    with pytest.raises(OperationsError, match="سقف ۲۰ مگابایت"):
        ops.add_content_asset(draft_id, source)
    assert ops.list_content_assets(draft_id) == []
    asset_dir = tmp_path / "bounded-assets" / "content-assets" / draft_id
    assert not asset_dir.exists() or list(asset_dir.iterdir()) == []
    store.close()


def test_content_draft_revision_and_qa_are_durable_after_database_reopen(tmp_path):
    database = tmp_path / "durable-content.sqlite3"
    store = Store(database)
    ops = BusinessOperations(store)
    draft_id = ops.create_content_draft(
        title="عنوان اولیه", body="متن اولیه", sources=["https://example.com/source"]
    )
    store.close()

    reopened = Store(database)
    ops = BusinessOperations(reopened)
    draft = ops.get_content_draft(draft_id)
    assert draft["title"] == "عنوان اولیه"
    assert draft["body"] == "متن اولیه"
    revision = ops.update_content_draft(
        draft_id, title="عنوان اصلاح‌شده", body="متن اصلاح‌شده"
    )
    assert revision == 1
    review_id = ops.record_content_qa(
        draft_id, {key: True for key in ops.CONTENT_QA_CHECKS},
        notes="بازبینی کامل مالک",
    )
    assert review_id
    reopened.close()

    final_store = Store(database)
    final_ops = BusinessOperations(final_store)
    final_draft = final_ops.get_content_draft(draft_id)
    assert final_draft["title"] == "عنوان اصلاح‌شده"
    assert final_draft["body"] == "متن اصلاح‌شده"
    assert final_draft["qa_status"] == "passed"
    revisions = final_ops.list_content_revisions(draft_id)
    assert len(revisions) == 1
    assert revisions[0]["title"] == "عنوان اولیه"
    assert revisions[0]["body"] == "متن اولیه"
    assert final_ops.list_content_qa_reviews(draft_id)[0]["id"] == review_id
    final_store.close()


def test_deleting_media_resets_passed_qa_and_requires_new_owner_review(tmp_path, monkeypatch):
    from vitrin_ai import operations as operations_module

    monkeypatch.setattr(
        operations_module, "app_data_dir", lambda: tmp_path / "delete-qa-assets"
    )
    store = Store(tmp_path / "delete-qa.sqlite3")
    ops = BusinessOperations(store)
    draft_id = ops.create_content_draft(title="پست تصویری", body="متن")
    source = tmp_path / "cover.png"
    source.write_bytes(b"image-for-qa")
    asset_id = ops.add_content_asset(draft_id, source)
    ops.record_content_qa(
        draft_id, {key: True for key in ops.CONTENT_QA_CHECKS}
    )
    assert ops.get_content_draft(draft_id)["qa_status"] == "passed"

    ops.delete_content_asset(asset_id)
    draft = ops.get_content_draft(draft_id)
    assert draft["qa_status"] == "needs_review"
    assert draft["qa_score"] == 0
    assert ops.list_content_assets(draft_id) == []
    store.close()


def test_schedule_requires_the_exact_reviewed_content_and_media_snapshot(tmp_path, monkeypatch):
    from datetime import datetime, timedelta
    from vitrin_ai import operations as operations_module

    monkeypatch.setattr(
        operations_module, "app_data_dir", lambda: tmp_path / "review-snapshot-assets"
    )
    store = Store(tmp_path / "review-snapshot.sqlite3")
    ops = BusinessOperations(store)
    draft_id = ops.create_content_draft(title="عنوان مصوب", body="متن مصوب")
    ops.record_content_qa(
        draft_id, {key: True for key in ops.CONTENT_QA_CHECKS}
    )
    reviewed_snapshot = ops.content_publication_snapshot_sha256(draft_id)

    ops.update_content_draft(draft_id, title="عنوان تغییرکرده", body="متن تغییرکرده")
    ops.record_content_qa(
        draft_id, {key: True for key in ops.CONTENT_QA_CHECKS}
    )
    scheduled_at = (
        datetime.now().astimezone() + timedelta(days=2)
    ).isoformat(timespec="minutes")
    with pytest.raises(OperationsError, match="پس از بازبینی تغییر کرده‌اند"):
        ops.plan_content_publication(
            draft_id, scheduled_at, owner_confirmed=True,
            expected_snapshot_sha256=reviewed_snapshot,
        )
    assert ops.list_content_calendar() == []
    store.close()


def test_schedule_snapshot_is_rechecked_after_sqlite_write_lock_acquisition(tmp_path, monkeypatch):
    from datetime import datetime, timedelta

    store = Store(tmp_path / "schedule-race.sqlite3")
    ops = BusinessOperations(store)
    draft_id = ops.create_content_draft(title="عنوان مصوب", body="متن مصوب")
    ops.record_content_qa(
        draft_id, {key: True for key in ops.CONTENT_QA_CHECKS}
    )
    expected = ops.content_publication_snapshot_sha256(draft_id)
    original_snapshot = ops.content_publication_snapshot_sha256
    calls = {"count": 0}

    def simulate_other_instance_edit(content_id):
        result = original_snapshot(content_id)
        calls["count"] += 1
        if calls["count"] == 1:
            store.db.execute(
                "UPDATE content_drafts SET body=? WHERE id=?",
                ("متن تغییرکرده هم‌زمان", content_id),
            )
            store.db.commit()
        return result

    monkeypatch.setattr(
        ops, "content_publication_snapshot_sha256", simulate_other_instance_edit
    )
    scheduled_at = (
        datetime.now().astimezone() + timedelta(days=2)
    ).isoformat(timespec="minutes")
    with pytest.raises(OperationsError, match="هنگام ثبت زمان‌بندی تغییر کرد"):
        ops.plan_content_publication(
            draft_id, scheduled_at, owner_confirmed=True,
            destination="my_channel", expected_snapshot_sha256=expected,
        )
    assert ops.list_content_calendar() == []
    store.close()


def test_channel_profile_rejects_numeric_or_malformed_public_username(tmp_path: Path):
    store, ops = setup_ops(tmp_path)
    profile = {key: "" for key in ops.CHANNEL_PROFILE_FIELDS}
    profile["public_channel_username"] = "123456789"
    with pytest.raises(OperationsError, match="شناسه عمومی کانال"):
        ops.save_channel_profile(profile)
    profile["public_channel_username"] = "https://eitaa.com/vitrin"
    with pytest.raises(OperationsError, match="شناسه عمومی کانال"):
        ops.save_channel_profile(profile)
    store.close()
