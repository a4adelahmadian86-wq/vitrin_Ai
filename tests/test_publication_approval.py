import ast
from pathlib import Path
from types import SimpleNamespace

from vitrin_ai import desktop


def test_explicit_approval_button_is_the_only_final_confirmation(monkeypatch):
    item = {
        "id": "approval-1",
        "status": "pending",
        "destination": "eitaayar:vitrin_Ai",
        "message": "متن کامل پست تأییدشده",
    }
    decisions = []
    publications = []

    class Store:
        def list_approvals(self):
            return [item]

        def decide_approval(self, approval_id, decision):
            decisions.append((approval_id, decision))
            item["status"] = decision

    class Window:
        destroyed = False

        def destroy(self):
            self.destroyed = True

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.store = Store()
    app.root = object()
    app.refresh = lambda: None
    app._publish_approved_eitaayar = lambda approval_id: publications.append(approval_id)
    window = Window()

    def unexpected_second_confirmation(*args, **kwargs):
        raise AssertionError("A second confirmation dialog must not appear.")

    monkeypatch.setattr(desktop.messagebox, "askyesno", unexpected_second_confirmation)

    app._popup_decide("approval-1", "approved", window)

    assert decisions == [("approval-1", "approved")]
    assert publications == ["approval-1"]
    assert window.destroyed


def test_content_library_actions_stop_when_draft_save_fails():
    import ast
    import inspect
    import textwrap

    source = textwrap.dedent(inspect.getsource(desktop.VitrinApp.open_content_library))
    tree = ast.parse(source)
    nested = {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    save = nested["save_draft"]
    save_returns = {
        node.value.value
        for node in ast.walk(save)
        if isinstance(node, ast.Return)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, bool)
    }
    assert save_returns == {True, False}

    for action_name in ("run_qa", "plan_schedule", "request_channel_publication"):
        action = nested[action_name]
        first = action.body[0]
        assert isinstance(first, ast.If)
        assert isinstance(first.test, ast.UnaryOp)
        assert isinstance(first.test.op, ast.Not)
        assert isinstance(first.test.operand, ast.Call)
        assert isinstance(first.test.operand.func, ast.Name)
        assert first.test.operand.func.id == "save_draft"
        assert isinstance(first.body[0], ast.Return)


def test_verified_media_preview_opens_exact_file_only_after_hash_check(tmp_path, monkeypatch):
    import hashlib

    source = tmp_path / "approved.png"
    payload = b"\x89PNG\r\n\x1a\n" + b"approved media bytes"
    source.write_bytes(payload)
    opened = []
    errors = []
    monkeypatch.setattr(desktop.os, "startfile", lambda path: opened.append(path), raising=False)
    monkeypatch.setattr(desktop.messagebox, "showerror", lambda *args, **kwargs: errors.append(args))
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)

    result = app._open_verified_media_preview(
        {
            "path": str(source),
            "name": source.name,
            "size": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        },
        parent=object(),
    )

    assert result is True
    assert opened == [str(source.resolve())]
    assert errors == []


def test_verified_media_preview_blocks_changed_file_without_opening(tmp_path, monkeypatch):
    import hashlib

    source = tmp_path / "approved.png"
    approved = b"\x89PNG\r\n\x1a\n" + b"approved media bytes"
    source.write_bytes(b"\x89PNG\r\n\x1a\n" + b"modified media bytes")
    opened = []
    errors = []
    monkeypatch.setattr(desktop.os, "startfile", lambda path: opened.append(path), raising=False)
    monkeypatch.setattr(desktop.messagebox, "showerror", lambda *args, **kwargs: errors.append(args))
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)

    result = app._open_verified_media_preview(
        {
            "path": str(source),
            "name": source.name,
            "size": len(approved),
            "sha256": hashlib.sha256(approved).hexdigest(),
        },
        parent=object(),
    )

    assert result is False
    assert opened == []
    assert len(errors) == 1
    assert "تغییر کرده" in errors[0][1]


def test_verified_media_preview_accepts_content_library_asset_shape(tmp_path, monkeypatch):
    import hashlib

    source = tmp_path / "library.png"
    payload = b"\x89PNG\r\n\x1a\n" + b"library media bytes"
    source.write_bytes(payload)
    opened = []
    monkeypatch.setattr(desktop.os, "startfile", lambda path: opened.append(path), raising=False)
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)

    result = app._open_verified_media_preview(
        {
            "stored_path": str(source),
            "name": source.name,
            "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        },
        parent=object(),
    )

    assert result is True
    assert opened == [str(source.resolve())]


def test_verified_media_preview_rejects_size_mismatch_before_opening(tmp_path, monkeypatch):
    import hashlib

    source = tmp_path / "approved.png"
    payload = b"\x89PNG\r\n\x1a\n" + b"approved media bytes"
    source.write_bytes(payload)
    opened = []
    errors = []
    monkeypatch.setattr(desktop.os, "startfile", lambda path: opened.append(path), raising=False)
    monkeypatch.setattr(desktop.messagebox, "showerror", lambda *args, **kwargs: errors.append(args))
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)

    result = app._open_verified_media_preview(
        {
            "path": str(source),
            "name": source.name,
            "size": len(payload) + 1,
            "sha256": hashlib.sha256(payload).hexdigest(),
        },
        parent=object(),
    )

    assert result is False
    assert opened == []
    assert len(errors) == 1


def test_verified_media_preview_rejects_non_media_attachment(tmp_path, monkeypatch):
    import hashlib

    source = tmp_path / "unexpected.exe"
    payload = b"MZ" + b"not an approved channel media file"
    source.write_bytes(payload)
    opened = []
    errors = []
    monkeypatch.setattr(desktop.os, "startfile", lambda path: opened.append(path), raising=False)
    monkeypatch.setattr(desktop.messagebox, "showerror", lambda *args, **kwargs: errors.append(args))
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)

    result = app._open_verified_media_preview(
        {
            "path": str(source),
            "name": source.name,
            "size": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        },
        parent=object(),
    )

    assert result is False
    assert opened == []
    assert len(errors) == 1
    assert "رسانه‌های مجاز" in errors[0][1]


def test_eitaayar_media_conversion_note_discloses_gif_and_webp_changes():
    note = desktop._eitaayar_media_conversion_note(
        [{"name": "animation.gif"}, {"name": "cover.webp"}]
    )
    assert "GIF به MP4" in note
    assert "WEBP به PNG" in note
    assert "فایل اصلی" in note


def test_eitaayar_media_conversion_note_is_empty_for_unconverted_media():
    assert desktop._eitaayar_media_conversion_note(
        [{"name": "cover.jpg"}, {"name": "clip.mp4"}, {"name": "guide.pdf"}]
    ) == ""



def test_content_library_exposes_verified_preview_for_selected_media():
    import ast
    import inspect
    import textwrap

    source = textwrap.dedent(inspect.getsource(desktop.VitrinApp.open_content_library))
    tree = ast.parse(source)
    nested = {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert "preview_media" in nested

    preview_button = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "Button"
        and any(
            keyword.arg == "text"
            and isinstance(keyword.value, ast.Constant)
            and keyword.value.value == "مشاهده رسانه انتخاب‌شده"
            for keyword in node.keywords
        )
    )
    command = next(keyword.value for keyword in preview_button.keywords if keyword.arg == "command")
    assert isinstance(command, ast.Name)
    assert command.id == "preview_media"


def test_verified_media_preview_rejects_mime_metadata_mismatch(tmp_path, monkeypatch):
    import hashlib

    source = tmp_path / "approved.png"
    payload = b"\x89PNG\r\n\x1a\n" + b"approved media bytes"
    source.write_bytes(payload)
    opened = []
    errors = []
    monkeypatch.setattr(desktop.os, "startfile", lambda path: opened.append(path), raising=False)
    monkeypatch.setattr(desktop.messagebox, "showerror", lambda *args, **kwargs: errors.append(args))
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)

    result = app._open_verified_media_preview(
        {
            "path": str(source),
            "name": source.name,
            "size": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "mime_type": "image/jpeg",
        },
        parent=object(),
    )

    assert result is False
    assert opened == []
    assert len(errors) == 1
    assert "نوع رسانه ثبت‌شده" in errors[0][1]



def test_eitaayar_file_method_ambiguity_is_disclosed_before_media_approval():
    note = desktop._eitaayar_file_method_ambiguity_note()
    assert "sendDocument" in note
    assert "sendFile" in note
    assert "هنوز زنده تأیید نشده" in note



def test_verified_media_preview_rejects_non_mapping_manifest(monkeypatch):
    errors = []
    monkeypatch.setattr(
        desktop.messagebox, "showerror",
        lambda *args, **kwargs: errors.append(args),
    )
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)

    result = app._open_verified_media_preview(None, parent=object())

    assert result is False
    assert len(errors) == 1
    assert "مشخصات رسانه تأییدشده معتبر نیست" in errors[0][1]


def test_all_desktop_media_uploads_pass_the_approved_snapshot_hash():
    source = Path(desktop.__file__).read_text(encoding="utf-8")
    syntax = ast.parse(source)
    calls = [
        node for node in ast.walk(syntax)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "send_file"
    ]
    assert len(calls) == 2

    expected_hash = ast.parse('approved_assets[0]["sha256"]', mode="eval").body
    for call in calls:
        expected_kw = next(
            (keyword for keyword in call.keywords if keyword.arg == "expected_sha256"),
            None,
        )
        assert expected_kw is not None
        assert ast.dump(expected_kw.value) == ast.dump(expected_hash)



def test_immediate_media_preflight_failures_are_reported_as_not_sent():
    import inspect

    source = inspect.getsource(desktop.VitrinApp._publish_approved_eitaayar)
    assert "except EitaaYarPreflightError as exc" in source
    assert "eitaayar.message_send_failed_before_network" in source
    assert "هیچ درخواست شبکه‌ای ارسال نشد" in source



def test_immediate_approval_rechecks_hypothetical_disclosure_before_send():
    import inspect

    source = inspect.getsource(desktop.VitrinApp._publish_approved_eitaayar)
    assert "validate_content_disclosure(draft[\"id\"])" in source
