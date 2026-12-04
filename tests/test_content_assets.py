from pathlib import Path

import pytest

from vitrin_ai.operations import BusinessOperations, OperationsError
from vitrin_ai.store import Store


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
        source.write_bytes(b"\x89PNG\r\n\x1a\n" + b"test image payload")
        asset_id = operations.add_content_asset(draft_id, source)
        assets = operations.list_content_assets(draft_id)
        assert len(assets) == 1
        asset = assets[0]
        assert asset["id"] == asset_id
        assert asset["name"] == "cover.png"
        assert Path(asset["stored_path"]).is_file()
        assert Path(asset["stored_path"]).read_bytes() == b"\x89PNG\r\n\x1a\n" + b"test image payload"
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
        source.write_bytes(b"\x89PNG\r\n\x1a\n" + b"test image payload")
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
