from pathlib import Path

import pytest

from vitrin_ai.store import Store, payload_hash


def test_task_persists_after_reopen(tmp_path: Path):
    path = tmp_path / "vitrin.sqlite3"
    store = Store(path)
    task_id = store.add_task("تحقیق بازار", "بررسی تقاضا")
    store.close()
    reopened = Store(path)
    assert any(task["id"] == task_id for task in reopened.list_tasks())
    reopened.close()


def test_approval_is_bound_to_exact_destination_and_message():
    first = payload_hash("کانال ویترین", "متن اول")
    changed_text = payload_hash("کانال ویترین", "متن دوم")
    changed_destination = payload_hash("مخاطب دیگر", "متن اول")
    assert first != changed_text
    assert first != changed_destination


def test_edit_creates_new_pending_request_and_supersedes_old(tmp_path: Path):
    store = Store(tmp_path / "vitrin.sqlite3")
    old_id = store.add_approval("کانال", "متن قدیمی")
    new_id = store.edit_approval(old_id, "کانال", "متن اصلاح‌شده")
    records = {item["id"]: item for item in store.list_approvals()}
    assert records[old_id]["status"] == "superseded"
    assert records[new_id]["status"] == "pending"
    assert records[old_id]["payload_sha256"] != records[new_id]["payload_sha256"]
    store.close()


def test_approval_is_single_decision(tmp_path: Path):
    store = Store(tmp_path / "vitrin.sqlite3")
    approval_id = store.add_approval("کانال", "پیام")
    store.decide_approval(approval_id, "approved")
    with pytest.raises(ValueError):
        store.decide_approval(approval_id, "rejected")
    store.close()
