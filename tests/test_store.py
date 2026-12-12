from pathlib import Path

import pytest

from vitrin_ai.store import Store, payload_hash, DatabaseIntegrityError


def test_task_persists_after_reopen(tmp_path: Path):
    path = tmp_path / "vitrin.sqlite3"
    store = Store(path)
    task_id = store.add_task("تحقیق بازار", "بررسی تقاضا")
    store.close()
    reopened = Store(path)
    assert any(task["id"] == task_id for task in reopened.list_tasks())
    reopened.close()


def test_task_lifecycle_requires_evidence_and_records_history(tmp_path: Path):
    store = Store(tmp_path / "task-lifecycle.sqlite3")
    task_id = store.add_task("تحقیق", "بررسی شواهد")
    store.update_task_status(task_id, "active")
    with pytest.raises(ValueError, match="نتیجه/دلیل"):
        store.update_task_status(task_id, "done")
    store.update_task_status(task_id, "blocked", note="نیازمند منبع مستقیم")
    task = next(item for item in store.list_tasks() if item["id"] == task_id)
    assert task["status"] == "blocked"
    assert task["blocked_reason"] == "نیازمند منبع مستقیم"
    with pytest.raises(ValueError, match="بازگشایی کار باید دلیل"):
        store.update_task_status(task_id, "queued")
    store.update_task_status(task_id, "queued", note="منبع پیدا شد")
    store.update_task_status(task_id, "active")
    store.update_task_status(task_id, "done", note="گزارش و پیوند منبع ثبت شد")
    task = next(item for item in store.list_tasks() if item["id"] == task_id)
    assert task["status"] == "done"
    assert task["completed_at"]
    assert task["result"] == "گزارش و پیوند منبع ثبت شد"
    events = store.db.execute(
        "SELECT COUNT(*) FROM events WHERE entity_id=? AND event_type='task.status_changed'",
        (task_id,),
    ).fetchone()[0]
    assert events == 5
    store.close()


def test_task_lifecycle_migrates_existing_task_table(tmp_path: Path):
    import sqlite3

    path = tmp_path / "legacy.sqlite3"
    db = sqlite3.connect(path)
    db.execute(
        "CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, details TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'queued', created_at TEXT NOT NULL)"
    )
    db.execute(
        "INSERT INTO tasks(id,title,details,status,created_at) VALUES('old','کار قدیمی','شرح','queued','2026-01-01T00:00:00+00:00')"
    )
    db.commit()
    db.close()

    store = Store(path)
    task = next(item for item in store.list_tasks() if item["id"] == "old")
    assert task["updated_at"] == task["created_at"]
    assert task["completed_at"] is None
    assert task["result"] == ""
    store.update_task_status("old", "active")
    store.close()


def test_approval_is_bound_to_exact_destination_and_message():
    first = payload_hash("کانال ویترین", "متن اول")
    changed_text = payload_hash("کانال ویترین", "متن دوم")
    changed_destination = payload_hash("مخاطب دیگر", "متن اول")
    assert first != changed_text
    assert first != changed_destination


def test_attachment_bytes_are_hashed_not_just_file_paths(tmp_path: Path):
    attachment = tmp_path / "draft.txt"
    attachment.write_text("نسخه اول", encoding="utf-8")
    store = Store(tmp_path / "vitrin.sqlite3")
    approval_id = store.add_approval("کانال", "متن پیام", [str(attachment)])
    first = store.list_approvals()[0]
    assert first["attachments"][0]["sha256"]
    assert first["attachments"][0]["size"] == len("نسخه اول".encode("utf-8"))
    store.decide_approval(approval_id, "approved")
    assert store.verify_approval_payload(approval_id, "کانال", "متن پیام", [str(attachment)])
    attachment.write_text("نسخه دوم", encoding="utf-8")
    assert not store.verify_approval_payload(approval_id, "کانال", "متن پیام", [str(attachment)])
    store.close()


def test_edit_creates_new_pending_request_and_supersedes_old(tmp_path: Path):
    store = Store(tmp_path / "vitrin.sqlite3")
    old_id = store.add_approval("کانال", "متن قدیمی")
    new_id = store.edit_approval(old_id, "کانال", "متن اصلاح‌شده")
    records = {item["id"]: item for item in store.list_approvals()}
    assert records[old_id]["status"] == "superseded"
    assert records[new_id]["status"] == "pending"
    assert records[old_id]["payload_sha256"] != records[new_id]["payload_sha256"]
    store.close()


def test_failed_edit_keeps_old_pending_request(tmp_path: Path):
    store = Store(tmp_path / "vitrin.sqlite3")
    old_id = store.add_approval("کانال", "متن قبلی")
    with pytest.raises(ValueError):
        store.edit_approval(old_id, "کانال", "متن جدید", [str(tmp_path / "missing.txt")])
    records = {item["id"]: item for item in store.list_approvals()}
    assert records[old_id]["status"] == "pending"
    store.close()


def test_approval_is_single_decision(tmp_path: Path):
    store = Store(tmp_path / "vitrin.sqlite3")
    approval_id = store.add_approval("کانال", "پیام")
    store.decide_approval(approval_id, "approved")
    with pytest.raises(ValueError):
        store.decide_approval(approval_id, "rejected")
    store.close()


def test_backup_snapshot_is_consistent_and_restorable(tmp_path: Path):
    database = tmp_path / "source.sqlite3"
    store = Store(database)
    task_id = store.add_task("پشتیبان‌گیری", "آزمون بازیابی")
    backup = store.backup_snapshot(tmp_path / "backups")
    assert backup.is_file()
    restored = Store(backup)
    assert any(task["id"] == task_id for task in restored.list_tasks())
    restored.close()
    store.close()


def test_local_settings_persist_across_reopen(tmp_path: Path):
    path = tmp_path / "settings.sqlite3"
    store = Store(path)
    store.set_setting("groq_free_tier_confirmed", "1")
    store.close()
    reopened = Store(path)
    assert reopened.get_setting("groq_free_tier_confirmed") == "1"
    assert reopened.get_setting("missing_setting", "0") == "0"
    reopened.close()


def test_setting_changes_are_audited(tmp_path: Path):
    store = Store(tmp_path / "settings-audit.sqlite3")
    store.set_setting("groq_owner_authorized", "1")
    event = store.db.execute(
        "SELECT event_type,entity_id,detail FROM events ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert tuple(event) == ("setting.updated", "groq_owner_authorized", "1")
    store.close()


def test_restore_snapshot_replaces_current_data_after_validation(tmp_path: Path):
    source = Store(tmp_path / "source.sqlite3")
    source.add_task("کار موجود در نسخه پشتیبان")
    backup = source.backup_snapshot(tmp_path / "backups")
    source.close()

    target = Store(tmp_path / "target.sqlite3")
    target.add_task("کار جدیدتر که باید با بازیابی جایگزین شود")
    target.restore_snapshot(backup)
    titles = [item["title"] for item in target.list_tasks()]
    assert titles == ["کار موجود در نسخه پشتیبان"]
    event = target.db.execute(
        "SELECT event_type FROM events ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert event["event_type"] == "database.restored"
    target.close()


def test_restore_rejects_unrelated_or_corrupt_database_without_mutation(tmp_path: Path):
    target = Store(tmp_path / "target.sqlite3")
    task_id = target.add_task("نباید حذف شود")
    unrelated = tmp_path / "unrelated.sqlite3"
    db = __import__("sqlite3").connect(unrelated)
    db.execute("CREATE TABLE unrelated (value TEXT)")
    db.commit()
    db.close()
    with pytest.raises(ValueError):
        target.restore_snapshot(unrelated)
    assert any(item["id"] == task_id for item in target.list_tasks())
    target.close()


def test_corrupt_database_requires_recovery_and_preserves_original(tmp_path: Path):
    path = tmp_path / "data" / "vitrin.sqlite3"
    store = Store(path)
    task_id = store.add_task("کار قبل از خرابی")
    snapshot = store.backup_snapshot(tmp_path / "backups")
    store.close()

    path.write_bytes(b"this is not a sqlite database")
    valid, _ = Store.inspect_database(path)
    assert not valid
    with pytest.raises(DatabaseIntegrityError):
        Store(path)

    recovered, preserved = Store.recover_from_snapshot(path, snapshot)
    assert preserved.is_file()
    assert preserved.read_bytes() == b"this is not a sqlite database"
    assert any(task["id"] == task_id for task in recovered.list_tasks())
    events = [row["event_type"] for row in recovered.db.execute("SELECT event_type FROM events")]
    assert "database.crash_recovered" in events
    recovered.close()


def test_recovery_rejects_invalid_snapshot_without_touching_corrupt_database(tmp_path: Path):
    path = tmp_path / "vitrin.sqlite3"
    path.write_bytes(b"broken database bytes")
    invalid = tmp_path / "invalid.sqlite3"
    invalid.write_bytes(b"not a snapshot")
    original = path.read_bytes()

    with pytest.raises(ValueError, match="سلامت فایل پشتیبان"):
        Store.recover_from_snapshot(path, invalid)
    assert path.read_bytes() == original



def test_concurrent_approval_decision_is_atomic_across_store_connections(tmp_path: Path):
    import threading

    path = tmp_path / "concurrent-approval.sqlite3"
    setup = Store(path)
    approval_id = setup.add_approval("@vitrin_Ai", "پست آزمایشی")
    setup.close()
    barrier = threading.Barrier(2)
    outcomes = []
    lock = threading.Lock()

    def decide(decision):
        store = Store(path)
        barrier.wait()
        try:
            store.decide_approval(approval_id, decision)
            result = "success"
        except ValueError:
            result = "rejected"
        finally:
            store.close()
        with lock:
            outcomes.append(result)

    threads = [
        threading.Thread(target=decide, args=("approved",)),
        threading.Thread(target=decide, args=("rejected",)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    assert all(not thread.is_alive() for thread in threads)
    assert sorted(outcomes) == ["rejected", "success"]
    check = Store(path)
    events = check.db.execute(
        "SELECT COUNT(*) FROM events WHERE entity_id=? AND event_type IN "
        "('approval.approved','approval.rejected')",
        (approval_id,),
    ).fetchone()[0]
    assert events == 1
    check.close()


def test_concurrent_publication_claim_is_one_shot_across_store_connections(tmp_path: Path):
    import threading

    path = tmp_path / "concurrent-send-claim.sqlite3"
    setup = Store(path)
    approval_id = setup.add_approval("@vitrin_Ai", "پست آزمایشی")
    setup.decide_approval(approval_id, "approved")
    setup.close()
    barrier = threading.Barrier(2)
    outcomes = []
    lock = threading.Lock()

    def claim():
        store = Store(path)
        barrier.wait()
        result = store.claim_eitaayar_publication(approval_id)
        store.close()
        with lock:
            outcomes.append(result)

    threads = [threading.Thread(target=claim), threading.Thread(target=claim)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    assert all(not thread.is_alive() for thread in threads)
    assert outcomes.count(True) == 1
    assert outcomes.count(False) == 1
    check = Store(path)
    assert check.db.execute(
        "SELECT COUNT(*) FROM events WHERE entity_id=? AND event_type='eitaayar.send_started'",
        (approval_id,),
    ).fetchone()[0] == 1
    assert check.db.execute(
        "SELECT COUNT(*) FROM eitaayar_send_claims WHERE approval_id=?",
        (approval_id,),
    ).fetchone()[0] == 1
    check.close()
