import pytest
from datetime import datetime, timedelta
from pathlib import Path

from vitrin_ai.operations import BusinessOperations, OperationsError
from vitrin_ai.store import Store


def make_ready_draft(tmp_path, monkeypatch, *, body="پست زمان‌بندی‌شده"):
    monkeypatch.setattr("vitrin_ai.operations.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    operations = BusinessOperations(store)
    content_id = operations.create_content_draft(title="پست", body=body)
    checks = {key: True for key in operations.CONTENT_QA_CHECKS}
    operations.record_content_qa(content_id, checks)
    original_plan = operations.plan_content_publication

    def plan_as_owner_reviewed(content_id, scheduled_at, **kwargs):
        if kwargs.get("destination"):
            kwargs.setdefault(
                "expected_snapshot_sha256",
                operations.content_publication_snapshot_sha256(content_id),
            )
        return original_plan(content_id, scheduled_at, **kwargs)

    operations.plan_content_publication_unreviewed = original_plan
    operations.plan_content_publication = plan_as_owner_reviewed
    return store, operations, content_id


def future_time(minutes=2):
    return (datetime.now().astimezone() + timedelta(minutes=minutes)).isoformat(timespec="minutes")



def test_external_schedule_requires_owner_reviewed_snapshot(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        with pytest.raises(OperationsError, match="snapshot دقیق نسخه‌ای"):
            operations.plan_content_publication_unreviewed(
                content_id, future_time(), owner_confirmed=True, destination="my_channel"
            )
        assert operations.list_content_calendar() == []
    finally:
        store.close()



def test_scheduled_publication_is_exactly_approved_and_due(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        scheduled_at = future_time(2)
        schedule_id = operations.plan_content_publication(
            content_id, scheduled_at, owner_confirmed=True, destination="@my_channel"
        )
        item = operations.get_content_calendar_item(schedule_id)
        assert item["publication_state"] == "ready"
        assert item["destination"] == "my_channel"
        assert item["approved_body_sha256"]
        due_at = datetime.fromisoformat(scheduled_at) + timedelta(seconds=1)
        assert [row["id"] for row in operations.list_due_content_calendar(now=due_at)] == [schedule_id]
    finally:
        store.close()


def test_scheduled_publication_claim_is_atomic_and_completed_once(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        assert operations.begin_scheduled_publication(schedule_id) is True
        assert operations.begin_scheduled_publication(schedule_id) is False
        operations.complete_scheduled_publication(
            schedule_id, message_id=123, chat_id=456, chat_username="my_channel"
        )
        item = operations.get_content_calendar_item(schedule_id)
        assert item["status"] == "published"
        assert item["publication_state"] == "published"
        assert item["published_message_id"] == "123"
        assert operations.begin_scheduled_publication(schedule_id) is False
    finally:
        store.close()





def test_schedule_rejects_numeric_destination_before_creating_a_record(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        with pytest.raises(OperationsError, match="ارسال پیام شخصی"):
            operations.plan_content_publication(
                content_id, future_time(), owner_confirmed=True, destination="-100123456789"
            )
        assert operations.list_content_calendar() == []
    finally:
        store.close()



def test_reject_ready_schedule_records_terminal_preflight_failure(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        assert operations.reject_ready_scheduled_publication(
            schedule_id, "توکن ایتایار در دسترس نیست"
        ) is True
        item = operations.get_content_calendar_item(schedule_id)
        assert item["status"] == "planned"
        assert item["publication_state"] == "failed"
        assert "توکن ایتایار" in item["publication_error"]
        assert operations.reject_ready_scheduled_publication(schedule_id, "تکرار") is False
        assert operations.begin_scheduled_publication(schedule_id) is False
    finally:
        store.close()



def test_scheduled_claim_holds_sqlite_write_lock_during_revalidation(tmp_path, monkeypatch):
    import sqlite3

    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    contender = sqlite3.connect(store.path, timeout=0.05)
    try:
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        original_get = operations.get_content_calendar_item

        def inspect_under_lock(item_id):
            assert store.db.in_transaction
            with pytest.raises(sqlite3.OperationalError, match="locked"):
                contender.execute("BEGIN IMMEDIATE")
            return original_get(item_id)

        monkeypatch.setattr(operations, "get_content_calendar_item", inspect_under_lock)
        assert operations.begin_scheduled_publication(schedule_id) is True
        assert original_get(schedule_id)["publication_state"] == "sending"
    finally:
        contender.close()
        store.close()



def test_ambiguous_and_interrupted_schedules_are_never_retried(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        first = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        assert operations.begin_scheduled_publication(first)
        operations.fail_scheduled_publication(first, "network timeout", ambiguous=True)
        assert operations.get_content_calendar_item(first)["publication_state"] == "ambiguous"
        with pytest.raises(OperationsError, match="نتیجه آن مبهم است"):
            operations.cancel_content_schedule(first)
        with pytest.raises(OperationsError, match="در حال ارسال یا در صف سروری ایتایار"):
            operations.update_content_draft(content_id, title="تغییر پس از ابهام", body="متن جدید")
        assert operations.list_due_content_calendar(now=datetime.now().astimezone() + timedelta(minutes=5)) == []

        second_content_id = operations.create_content_draft(
            title="پست دوم", body="متن دوم"
        )
        operations.record_content_qa(
            second_content_id, {key: True for key in operations.CONTENT_QA_CHECKS}
        )
        second = operations.plan_content_publication(
            second_content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        assert operations.begin_scheduled_publication(second)
        assert operations.reconcile_interrupted_publications() == 1
        assert operations.get_content_calendar_item(second)["publication_state"] == "ambiguous"
        assert operations.begin_scheduled_publication(second) is False
    finally:
        store.close()


def test_content_edit_and_qa_block_cancel_unsent_schedule(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        first = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        operations.update_content_draft(content_id, title="نسخه جدید", body="متن اصلاح‌شده")
        assert operations.get_content_calendar_item(first)["status"] == "cancelled"

        checks = {key: True for key in operations.CONTENT_QA_CHECKS}
        operations.record_content_qa(content_id, checks)
        second = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        operations.set_content_qa(content_id, "needs_review")
        assert operations.get_content_calendar_item(second)["status"] == "cancelled"
    finally:
        store.close()


def test_late_schedule_expires_instead_of_posting_stale_content(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        scheduled_at = future_time(1)
        schedule_id = operations.plan_content_publication(
            content_id, scheduled_at, owner_confirmed=True, destination="my_channel"
        )
        late = datetime.fromisoformat(scheduled_at) + timedelta(minutes=16)
        assert operations.expire_overdue_content_schedules(now=late) == 1
        item = operations.get_content_calendar_item(schedule_id)
        assert item["publication_state"] == "expired"
        assert operations.list_due_content_calendar(now=late) == []
    finally:
        store.close()


def test_internal_calendar_entry_is_not_automatically_dispatched(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True
        )
        item = operations.get_content_calendar_item(schedule_id)
        assert item["publication_state"] == "internal"
        assert operations.list_due_content_calendar(
            now=datetime.fromisoformat(item["scheduled_at"]) + timedelta(minutes=1)
        ) == []
    finally:
        store.close()


def test_scheduled_publication_snapshots_one_media_hash(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch, body="کپشن کوتاه")
    try:
        source = tmp_path / "cover.png"
        source.write_bytes(b"approved media bytes")
        operations.add_content_asset(content_id, source)
        operations.record_content_qa(
            content_id, {key: True for key in operations.CONTENT_QA_CHECKS}
        )
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        item = operations.get_content_calendar_item(schedule_id)
        assert len(item["attachments"]) == 1
        assert item["attachments"][0]["sha256"]
        assert item["attachments"][0]["stored_path"]
    finally:
        store.close()


def test_scheduled_publication_rejects_multiple_media_and_long_caption(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch, body="x" * 1001)
    try:
        source_a = tmp_path / "a.png"
        source_b = tmp_path / "b.png"
        source_a.write_bytes(b"a")
        source_b.write_bytes(b"b")
        operations.add_content_asset(content_id, source_a)
        operations.record_content_qa(
            content_id, {key: True for key in operations.CONTENT_QA_CHECKS}
        )
        with pytest.raises(OperationsError, match="۱۰۰۰ نویسه"):
            operations.plan_content_publication(
                content_id, future_time(), owner_confirmed=True, destination="my_channel"
            )
        operations.update_content_draft(content_id, title="پست", body="کپشن")
        operations.record_content_qa(
            content_id, {key: True for key in operations.CONTENT_QA_CHECKS}
        )
        operations.add_content_asset(content_id, source_b)
        operations.record_content_qa(
            content_id, {key: True for key in operations.CONTENT_QA_CHECKS}
        )
        with pytest.raises(OperationsError, match="یک رسانه"):
            operations.plan_content_publication(
                content_id, future_time(), owner_confirmed=True, destination="my_channel"
            )
    finally:
        store.close()


def test_media_change_invalidates_scheduled_publication(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch, body="کپشن")
    try:
        source = tmp_path / "cover.png"
        source.write_bytes(b"image")
        asset_id = operations.add_content_asset(content_id, source)
        operations.record_content_qa(
            content_id, {key: True for key in operations.CONTENT_QA_CHECKS}
        )
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        operations.delete_content_asset(asset_id)
        item = operations.get_content_calendar_item(schedule_id)
        assert item["status"] == "cancelled"
    finally:
        store.close()


def test_draft_and_media_cannot_change_while_publication_is_sending(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch, body="کپشن")
    try:
        source = tmp_path / "cover.png"
        source.write_bytes(b"approved image")
        asset_id = operations.add_content_asset(content_id, source)
        operations.record_content_qa(
            content_id, {key: True for key in operations.CONTENT_QA_CHECKS}
        )
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        assert operations.begin_scheduled_publication(schedule_id)
        with pytest.raises(OperationsError, match="در حال ارسال یا در صف سروری ایتایار"):
            operations.update_content_draft(content_id, title="ویرایش", body="متن جدید")
        with pytest.raises(OperationsError, match="در حال ارسال یا در صف سروری ایتایار"):
            operations.add_content_asset(content_id, source)
        with pytest.raises(OperationsError, match="در حال ارسال یا در صف سروری ایتایار"):
            operations.delete_content_asset(asset_id)
        with pytest.raises(OperationsError, match="در حال ارسال یا در صف سروری ایتایار"):
            operations.record_content_qa(
                content_id, {key: True for key in operations.CONTENT_QA_CHECKS}
            )
    finally:
        store.close()



def test_remote_eitaayar_schedule_is_persisted_and_never_locally_retried(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        assert operations.begin_scheduled_publication(schedule_id)
        operations.complete_remote_scheduled_publication(
            schedule_id, message_id=987, chat_id=-100123456789, chat_username="my_channel"
        )
        item = operations.get_content_calendar_item(schedule_id)
        assert item["status"] == "planned"
        assert item["publication_state"] == "remote_scheduled"
        assert item["remote_schedule_id"] == "987"
        assert item["published_chat_username"] == "my_channel"
        assert operations.list_due_content_calendar(
            now=datetime.now().astimezone() + timedelta(days=2)
        ) == []
        with pytest.raises(OperationsError):
            operations.cancel_content_schedule(schedule_id)
        with pytest.raises(OperationsError, match="در حال ارسال یا در صف سروری ایتایار"):
            operations.update_content_draft(content_id, title="تغییر", body="متن جدید")
        with pytest.raises(OperationsError, match="در حال ارسال یا در صف سروری ایتایار"):
            operations.record_content_qa(
                content_id, {key: True for key in operations.CONTENT_QA_CHECKS}
            )
    finally:
        store.close()


def test_remote_scheduled_content_cannot_be_cancelled_or_edited(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        assert operations.begin_scheduled_publication(schedule_id)
        operations.complete_remote_scheduled_publication(
            schedule_id, message_id=988, chat_id=-100123456789, chat_username="my_channel"
        )
        with pytest.raises(OperationsError):
            operations.cancel_content_schedule(schedule_id)
        with pytest.raises(OperationsError, match="در حال ارسال یا در صف سروری ایتایار"):
            operations.update_content_draft(content_id, title="تغییر", body="متن جدید")
    finally:
        store.close()



def test_one_active_or_ambiguous_external_schedule_per_draft(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        first = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        assert operations.begin_scheduled_publication(first)
        operations.complete_remote_scheduled_publication(
            first, message_id=989, chat_id=-100123456789, chat_username="my_channel"
        )
        with pytest.raises(OperationsError, match="برنامه انتشار فعال"):
            operations.plan_content_publication(
                content_id, future_time(20), owner_confirmed=True, destination="my_channel"
            )
    finally:
        store.close()



def test_owner_can_resolve_ambiguous_schedule_after_manual_eitaayar_check(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        found = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        assert operations.begin_scheduled_publication(found)
        operations.fail_scheduled_publication(found, "network timeout", ambiguous=True)
        with pytest.raises(OperationsError, match="تأیید صریح مالک"):
            operations.resolve_ambiguous_scheduled_publication(
                found, found_in_eitaayar=False
            )
        operations.resolve_ambiguous_scheduled_publication(
            found, found_in_eitaayar=True, owner_confirmed=True, remote_schedule_id="remote-123"
        )
        item = operations.get_content_calendar_item(found)
        assert item["publication_state"] == "remote_scheduled"
        assert item["remote_schedule_id"] == "remote-123"
        with pytest.raises(OperationsError, match="در حال ارسال یا در صف سروری ایتایار"):
            operations.update_content_draft(content_id, title="تغییر", body="متن جدید")

        not_found_content = operations.create_content_draft(title="پست دیگر", body="متن دیگر")
        operations.record_content_qa(
            not_found_content, {key: True for key in operations.CONTENT_QA_CHECKS}
        )
        not_found = operations.plan_content_publication(
            not_found_content, future_time(), owner_confirmed=True, destination="my_channel"
        )
        assert operations.begin_scheduled_publication(not_found)
        operations.fail_scheduled_publication(not_found, "network timeout", ambiguous=True)
        operations.resolve_ambiguous_scheduled_publication(
            not_found, found_in_eitaayar=False, owner_confirmed=True
        )
        assert operations.get_content_calendar_item(not_found)["publication_state"] == "failed"
        operations.update_content_draft(not_found_content, title="نسخه اصلاحی", body="متن تازه")
    finally:
        store.close()



def test_owner_can_record_remote_schedule_cancelled_in_eitaayar_panel(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        assert operations.begin_scheduled_publication(schedule_id)
        operations.complete_remote_scheduled_publication(
            schedule_id, message_id=990, chat_id=-100123456789, chat_username="my_channel"
        )
        with pytest.raises(OperationsError, match="تأیید صریح مالک"):
            operations.confirm_remote_schedule_cancelled(schedule_id)
        operations.confirm_remote_schedule_cancelled(schedule_id, owner_confirmed=True)
        item = operations.get_content_calendar_item(schedule_id)
        assert item["status"] == "cancelled"
        assert item["publication_state"] == "cancelled"
        operations.update_content_draft(content_id, title="نسخه جدید", body="متن جدید")
    finally:
        store.close()



def test_begin_scheduled_publication_rechecks_title_and_sources_snapshot(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        item = operations.get_content_calendar_item(schedule_id)
        assert item["approved_snapshot_sha256"] == operations.content_publication_snapshot_sha256(content_id)
        store.db.execute(
            "UPDATE content_drafts SET title=? WHERE id=?",
            ("عنوان تغییرکرده بدون بازبینی", content_id),
        )
        store.db.commit()
        with pytest.raises(OperationsError, match="عنوان، متن، منابع"):
            operations.begin_scheduled_publication(schedule_id)
        assert operations.get_content_calendar_item(schedule_id)["publication_state"] == "ready"
    finally:
        store.close()



def test_begin_scheduled_publication_rechecks_body_hash_before_claim(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(tmp_path, monkeypatch)
    try:
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        store.db.execute(
            "UPDATE content_drafts SET body=? WHERE id=?",
            ("متن دستکاری‌شده", content_id),
        )
        store.db.commit()
        with pytest.raises(OperationsError, match="متن پست پس از تأیید"):
            operations.begin_scheduled_publication(schedule_id)
        assert operations.get_content_calendar_item(schedule_id)["publication_state"] == "ready"
    finally:
        store.close()


def test_begin_scheduled_publication_rechecks_media_hash_before_claim(tmp_path, monkeypatch):
    store, operations, content_id = make_ready_draft(
        tmp_path, monkeypatch, body="کپشن کوتاه"
    )
    try:
        source = tmp_path / "approved.png"
        source.write_bytes(b"approved-image")
        operations.add_content_asset(content_id, source)
        operations.record_content_qa(
            content_id, {key: True for key in operations.CONTENT_QA_CHECKS}
        )
        schedule_id = operations.plan_content_publication(
            content_id, future_time(), owner_confirmed=True, destination="my_channel"
        )
        asset = operations.list_content_assets(content_id)[0]
        Path(asset["stored_path"]).write_bytes(b"replaced-image")
        with pytest.raises(OperationsError, match="تمامیت رسانه"):
            operations.begin_scheduled_publication(schedule_id)
        assert operations.get_content_calendar_item(schedule_id)["publication_state"] == "ready"
    finally:
        store.close()


def test_external_schedule_rejects_title_over_api_limit_before_recording(tmp_path, monkeypatch):
    store, operations, _ = make_ready_draft(tmp_path, monkeypatch)
    try:
        content_id = operations.create_content_draft(title="عنوان" * 60, body="متن")
        operations.record_content_qa(
            content_id, {key: True for key in operations.CONTENT_QA_CHECKS}
        )
        with pytest.raises(OperationsError, match="۲۵۵ نویسه"):
            operations.plan_content_publication(
                content_id, future_time(), owner_confirmed=True, destination="my_channel"
            )
        assert operations.list_content_calendar() == []
    finally:
        store.close()
