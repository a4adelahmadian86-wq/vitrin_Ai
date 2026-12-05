import io
from pathlib import Path

import pytest
from PIL import Image

from vitrin_ai.operations import BusinessOperations, OperationsError
from vitrin_ai.store import Store


def _image_bytes(image_format, color=(20, 40, 60)):
    stream = io.BytesIO()
    Image.new("RGB", (4, 3), color).save(stream, format=image_format)
    return stream.getvalue()


def _png_bytes(color=(20, 40, 60)):
    return _image_bytes("PNG", color)


def _jpeg_bytes(color=(20, 40, 60)):
    return _image_bytes("JPEG", color)


def make_operations(tmp_path, monkeypatch):
    monkeypatch.setattr("vitrin_ai.operations.app_data_dir", lambda: tmp_path / "appdata")
    store = Store(tmp_path / "vitrin.sqlite3")
    operations = BusinessOperations(store)
    draft_id = operations.create_content_draft(
        title="پست آزمایشی", body="متن آزمایشی برای کانال"
    )
    return store, operations, draft_id


def test_content_asset_is_copied_hashed_and_listed(tmp_path, monkeypatch):
    store, operations, draft_id = make_operations(tmp_path, monkeypatch)
    try:
        source = tmp_path / "cover.png"
        source.write_bytes(_png_bytes())
        asset_id = operations.add_content_asset(draft_id, source)
        assets = operations.list_content_assets(draft_id)
        assert len(assets) == 1
        asset = assets[0]
        assert asset["id"] == asset_id
        assert asset["name"] == "cover.png"
        assert Path(asset["stored_path"]).is_file()
        assert Path(asset["stored_path"]).read_bytes() == _png_bytes()
        assert operations.verify_content_asset(asset)
        assert asset["sha256"]
    finally:
        store.close()


def test_content_asset_rejects_unsupported_mime_and_missing_draft(tmp_path, monkeypatch):
    store, operations, draft_id = make_operations(tmp_path, monkeypatch)
    try:
        bad = tmp_path / "script.exe"
        bad.write_bytes(b"not media")
        with pytest.raises(OperationsError, match="قالب رسانه"):
            operations.add_content_asset(draft_id, bad)
        with pytest.raises(OperationsError, match="پیدا نشد"):
            operations.add_content_asset("missing", bad)
        mislabeled = tmp_path / "fake.png"
        mislabeled.write_bytes(b"not a PNG file")
        with pytest.raises(OperationsError, match="محتوای واقعی"):
            operations.add_content_asset(draft_id, mislabeled)
    finally:
        store.close()


def test_content_asset_verification_rejects_mismatched_mime_metadata(tmp_path, monkeypatch):
    store, operations, draft_id = make_operations(tmp_path, monkeypatch)
    try:
        source = tmp_path / "cover.png"
        source.write_bytes(_png_bytes())
        operations.add_content_asset(draft_id, source)
        asset = operations.list_content_assets(draft_id)[0]
        assert operations.verify_content_asset(asset)
        asset["mime_type"] = "image/jpeg"
        assert not operations.verify_content_asset(asset)
    finally:
        store.close()


def test_content_asset_rejects_oversize_file(tmp_path, monkeypatch):
    store, operations, draft_id = make_operations(tmp_path, monkeypatch)
    try:
        large = tmp_path / "large.png"
        large.write_bytes(b"x" * (20 * 1024 * 1024 + 1))
        with pytest.raises(OperationsError, match="۲۰ مگابایت"):
            operations.add_content_asset(draft_id, large)
    finally:
        store.close()


def test_content_asset_tampering_is_detected_and_delete_removes_it(tmp_path, monkeypatch):
    store, operations, draft_id = make_operations(tmp_path, monkeypatch)
    try:
        source = tmp_path / "photo.jpg"
        source.write_bytes(b"\xff\xd8\xff" + b"test jpeg payload")
        asset_id = operations.add_content_asset(draft_id, source)
        asset = operations.list_content_assets(draft_id)[0]
        Path(asset["stored_path"]).write_bytes(b"tampered")
        assert not operations.verify_content_asset(asset)
        Path(asset["stored_path"]).write_bytes(b"\xff\xd8\xff" + b"test jpeg payload")
        operations.delete_content_asset(asset_id)
        assert operations.list_content_assets(draft_id) == []
        assert not Path(asset["stored_path"]).exists()
    finally:
        store.close()


def test_adding_or_removing_media_invalidates_previous_content_qa(tmp_path, monkeypatch):
    store, operations, draft_id = make_operations(tmp_path, monkeypatch)
    try:
        all_checks = {key: True for key in operations.CONTENT_QA_CHECKS}
        operations.record_content_qa(draft_id, all_checks)
        assert operations.get_content_draft(draft_id)["qa_status"] == "passed"

        source = tmp_path / "cover.png"
        source.write_bytes(_png_bytes())
        asset_id = operations.add_content_asset(draft_id, source)
        assert operations.get_content_draft(draft_id)["qa_status"] == "draft"

        operations.record_content_qa(draft_id, all_checks)
        assert operations.get_content_draft(draft_id)["qa_status"] == "passed"

        operations.delete_content_asset(asset_id)
        assert operations.get_content_draft(draft_id)["qa_status"] == "draft"

        events = [
            row["event_type"]
            for row in store.db.execute(
                "SELECT event_type FROM events WHERE entity_id=? ORDER BY created_at",
                (draft_id,),
            ).fetchall()
        ]
        assert events.count("content_draft.qa_invalidated_by_media_change") == 2
    finally:
        store.close()


def test_content_tree_status_refresh_updates_qa_without_reloading_draft_fields():
    from vitrin_ai.desktop import _refresh_content_tree_status

    class FakeTree:
        def __init__(self):
            self.items = {"draft-1": {"qa": "QA موفق", "updated": "old"}}

        def exists(self, item_id):
            return item_id in self.items

        def set(self, item_id, column, value):
            self.items[item_id][column] = value

    class FakeOperations:
        def get_content_draft(self, content_id):
            assert content_id == "draft-1"
            return {
                "qa_status": "draft",
                "updated_at": "2026-12-04T16:30:00+00:00",
                "body": "newly edited but unsaved text must remain untouched in the editor",
            }

    tree = FakeTree()
    assert _refresh_content_tree_status(tree, FakeOperations(), "draft-1") is True
    assert tree.items["draft-1"] == {
        "qa": "پیش‌نویس",
        "updated": "2026-12-04T16:30",
    }


def test_content_tree_status_refresh_ignores_missing_or_deleted_draft():
    from vitrin_ai.desktop import _refresh_content_tree_status

    class FakeTree:
        def exists(self, item_id):
            return False

    class FakeOperations:
        def get_content_draft(self, content_id):
            raise AssertionError("Missing tree rows must not query or reload the draft.")

    assert _refresh_content_tree_status(FakeTree(), FakeOperations(), "missing") is False
    assert _refresh_content_tree_status(FakeTree(), FakeOperations(), "") is False


def test_visual_brief_is_saved_separately_and_preserved_in_revision_history(tmp_path, monkeypatch):
    store, operations, draft_id = make_operations(tmp_path, monkeypatch)
    try:
        operations.update_content_draft(
            draft_id,
            title="پست آزمایشی",
            body="متن آزمایشی برای کانال",
            visual_brief="تصویر مینیمال با فضای خالی برای تیتر فارسی",
        )
        current = operations.get_content_draft(draft_id)
        assert current["body"] == "متن آزمایشی برای کانال"
        assert current["visual_brief"] == "تصویر مینیمال با فضای خالی برای تیتر فارسی"

        revision = operations.list_content_revisions(draft_id)[0]
        assert revision["body"] == "متن آزمایشی برای کانال"
        assert revision["visual_brief"] == ""

        operations.update_content_draft(
            draft_id,
            title="پست آزمایشی",
            body="متن ویرایش‌شده",
            visual_brief="نمای نزدیک از محصول، پس‌زمینه روشن",
        )
        previous = operations.list_content_revisions(draft_id)[0]
        assert previous["visual_brief"] == "تصویر مینیمال با فضای خالی برای تیتر فارسی"
        assert operations.get_content_draft(draft_id)["visual_brief"] == "نمای نزدیک از محصول، پس‌زمینه روشن"
    finally:
        store.close()


def test_visual_brief_schema_migrates_existing_local_databases(tmp_path):
    store = Store(tmp_path / "legacy.sqlite3")
    try:
        store.db.execute(
            """CREATE TABLE content_drafts (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL,
                channel TEXT NOT NULL DEFAULT 'eitaa',
                sources_json TEXT NOT NULL DEFAULT '[]',
                qa_status TEXT NOT NULL DEFAULT 'draft',
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            )"""
        )
        store.db.execute(
            """CREATE TABLE content_draft_revisions (
                id TEXT PRIMARY KEY, content_id TEXT NOT NULL,
                revision_no INTEGER NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
                body_sha256 TEXT NOT NULL, sources_json TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL, UNIQUE(content_id, revision_no)
            )"""
        )
        store.db.commit()

        operations = BusinessOperations(store)
        draft_id = operations.create_content_draft(
            title="پست قدیمی", body="متن", visual_brief="بریف مهاجرت‌یافته"
        )
        assert operations.get_content_draft(draft_id)["visual_brief"] == "بریف مهاجرت‌یافته"
        operations.update_content_draft(
            draft_id, title="پست قدیمی", body="متن", visual_brief="بریف جدید"
        )
        assert operations.list_content_revisions(draft_id)[0]["visual_brief"] == "بریف مهاجرت‌یافته"
        columns = {
            row["name"] for row in store.db.execute("PRAGMA table_info(content_draft_revisions)")
        }
        assert "visual_brief" in columns
    finally:
        store.close()


def test_visual_brief_rejects_non_text_and_oversized_values(tmp_path, monkeypatch):
    store, operations, draft_id = make_operations(tmp_path, monkeypatch)
    try:
        with pytest.raises(OperationsError, match="بریف بصری باید متن"):
            operations.update_content_draft(
                draft_id, title="عنوان", body="متن", visual_brief=123
            )
        with pytest.raises(OperationsError, match="۲۵۰۰ نویسه"):
            operations.update_content_draft(
                draft_id, title="عنوان", body="متن", visual_brief="x" * 2501
            )
    finally:
        store.close()



def test_content_asset_rejects_corrupt_image_with_matching_signature(tmp_path, monkeypatch):
    store, operations, draft_id = make_operations(tmp_path, monkeypatch)
    try:
        source = tmp_path / "broken.png"
        source.write_bytes(b"\x89PNG\r\n\x1a\n" + b"not a real image")
        with pytest.raises(OperationsError, match="رمزگشایی نشد"):
            operations.add_content_asset(draft_id, source)
        assert operations.list_content_assets(draft_id) == []
    finally:
        store.close()
