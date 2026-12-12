import ast
from pathlib import Path
from types import SimpleNamespace

from vitrin_ai import desktop


def test_eitaayar_approval_is_blocked_without_current_channel_attestation(monkeypatch):
    item = {
        "id": "approval-1",
        "status": "pending",
        "destination": "eitaayar:vitrin_Ai",
        "message": "متن کامل پست تأییدشده",
    }
    decisions = []
    publications = []
    warnings = []

    class Store:
        def list_approvals(self):
            return [item]

        def get_setting(self, key, default=""):
            return default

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

    monkeypatch.setattr(
        desktop.messagebox, "showwarning",
        lambda *args, **kwargs: warnings.append(args[0]),
    )

    app._popup_decide("approval-1", "approved", window)

    assert decisions == []
    assert publications == []
    assert item["status"] == "pending"
    assert window.destroyed is False
    assert warnings == ["اتصال کانال نیازمند بررسی است"]


def test_eitaayar_approval_is_allowed_after_current_diagnostic_and_owner_attestation(monkeypatch):
    item = {
        "id": "approval-owner-approved",
        "status": "pending",
        "destination": "eitaayar:vitrin_Ai",
        "message": "متن کامل پست",
    }
    decisions = []
    publications = []
    warnings = []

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
    app._require_verified_eitaayar_channel = lambda channel: channel
    app._publish_approved_eitaayar = lambda approval_id: publications.append(approval_id)
    window = Window()
    monkeypatch.setattr(
        desktop.messagebox, "showwarning",
        lambda *args, **kwargs: warnings.append(args[0]),
    )

    assert desktop.EitaaYarClient.OUTBOUND_PUBLICATION_ENABLED is True
    app._popup_decide("approval-owner-approved", "approved", window)

    assert decisions == [("approval-owner-approved", "approved")]
    assert publications == ["approval-owner-approved"]
    assert item["status"] == "approved"
    assert window.destroyed is True
    assert warnings == []


def test_direct_eitaayar_publication_entry_point_rejects_missing_approval_before_network(monkeypatch):
    errors = []

    class Database:
        def execute(self, *args, **kwargs):
            return SimpleNamespace(fetchone=lambda: None)

    class Store:
        db = Database()
        def list_approvals(self):
            return []

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.store = Store()
    app.root = object()
    app._publishing_approvals = set()
    monkeypatch.setattr(
        desktop.messagebox, "showerror",
        lambda *args, **kwargs: errors.append(args),
    )

    app._publish_approved_eitaayar("approval-direct-call")

    assert app._publishing_approvals == set()
    assert errors and errors[0][0] == "انتشار متوقف شد"
def test_approval_popup_enables_only_after_current_owner_attestation():
    import inspect

    source = inspect.getsource(desktop.VitrinApp._show_approval_popup)
    assert "EitaaYarClient.OUTBOUND_PUBLICATION_ENABLED" in source
    assert "مالک باید ثبت همین کانال عمومی" in source
    assert 'state="normal" if approval_ready else "disabled"' in source
    assert "با تأیید این پنجره" in source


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

    for action_name in ("run_qa", "request_channel_publication"):
        action = nested[action_name]
        guard = next(
            (
                node for node in action.body
                if isinstance(node, ast.If)
                and isinstance(node.test, ast.UnaryOp)
                and isinstance(node.test.op, ast.Not)
                and isinstance(node.test.operand, ast.Call)
                and isinstance(node.test.operand.func, ast.Name)
                and node.test.operand.func.id == "save_draft"
            ),
            None,
        )
        assert guard is not None
        assert isinstance(guard.body[0], ast.Return)

    schedule = nested["plan_schedule"]
    assert isinstance(schedule.body[0], ast.Expr)
    assert isinstance(schedule.body[0].value, ast.Call)
    assert isinstance(schedule.body[0].value.func, ast.Attribute)
    assert schedule.body[0].value.func.attr == "showinfo"
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "plan_content_publication"
        for node in ast.walk(schedule)
    )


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
    assert "_show_verified_media_preview" in inspect.getsource(desktop.VitrinApp._show_approval_popup)
    assert "_show_verified_media_preview" in inspect.getsource(desktop.VitrinApp.open_content_library)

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
    assert "_show_verified_media_preview" in ast.unparse(nested["preview_media"])


def _png_bytes_for_preview():
    from io import BytesIO
    from PIL import Image

    stream = BytesIO()
    Image.new("RGB", (32, 20), (20, 90, 160)).save(stream, format="PNG")
    return stream.getvalue()


def _fake_preview_widgets(monkeypatch):
    created_windows = []
    created_labels = []

    class FakeWidget:
        def __init__(self, *args, **kwargs):
            self.args = args
            self.kwargs = kwargs
            self.image = None
            self.packed = False
            created_labels.append(self)

        def pack(self, *args, **kwargs):
            self.packed = True

        def title(self, value):
            self.window_title = value

        def geometry(self, value):
            self.window_geometry = value

        def minsize(self, *args):
            self.minimum_size = args

        def transient(self, parent):
            self.parent = parent

        def protocol(self, *args):
            self.protocol_args = args

        def destroy(self):
            self.destroyed = True

    def create_window(parent):
        window = FakeWidget(parent)
        created_windows.append(window)
        return window

    monkeypatch.setattr(desktop.tk, "Toplevel", create_window)
    monkeypatch.setattr(desktop.ttk, "Frame", FakeWidget)
    monkeypatch.setattr(desktop.ttk, "Label", FakeWidget)
    monkeypatch.setattr(desktop.ttk, "Button", FakeWidget)
    photo = object()
    monkeypatch.setattr(desktop.ImageTk, "PhotoImage", lambda image, master: photo)
    return created_windows, created_labels, photo


def test_embedded_preview_renders_verified_png_inside_vitrin(tmp_path, monkeypatch):
    import hashlib

    source = tmp_path / "approved.png"
    payload = _png_bytes_for_preview()
    source.write_bytes(payload)
    windows, labels, photo = _fake_preview_widgets(monkeypatch)
    opened_externally = []
    monkeypatch.setattr(desktop.os, "startfile", lambda path: opened_externally.append(path), raising=False)
    errors = []
    monkeypatch.setattr(desktop.messagebox, "showerror", lambda *args, **kwargs: errors.append(args))
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)

    result = app._show_verified_media_preview(
        {
            "stored_path": str(source),
            "name": source.name,
            "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "mime_type": "image/png",
        },
        parent=object(),
    )

    assert result is True
    assert len(windows) == 1
    assert any(label.kwargs.get("image") is photo for label in labels)
    assert opened_externally == []
    assert errors == []


def test_embedded_preview_rejects_changed_image_before_opening_window(tmp_path, monkeypatch):
    import hashlib

    source = tmp_path / "approved.png"
    approved = _png_bytes_for_preview()
    source.write_bytes(approved[:-1] + b"X")
    windows, _labels, _photo = _fake_preview_widgets(monkeypatch)
    errors = []
    monkeypatch.setattr(desktop.messagebox, "showerror", lambda *args, **kwargs: errors.append(args))
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)

    result = app._show_verified_media_preview(
        {
            "stored_path": str(source),
            "name": source.name,
            "size_bytes": len(approved),
            "sha256": hashlib.sha256(approved).hexdigest(),
            "mime_type": "image/png",
        },
        parent=object(),
    )

    assert result is False
    assert windows == []
    assert len(errors) == 1
    assert "تغییر کرده" in errors[0][1]


def test_embedded_preview_discloses_first_frame_for_animated_gif(tmp_path, monkeypatch):
    from io import BytesIO
    import hashlib
    from PIL import Image

    stream = BytesIO()
    first = Image.new("RGB", (12, 12), "red")
    second = Image.new("RGB", (12, 12), "blue")
    first.save(stream, format="GIF", save_all=True, append_images=[second], duration=100, loop=0)
    payload = stream.getvalue()
    source = tmp_path / "animated.gif"
    source.write_bytes(payload)
    _windows, labels, _photo = _fake_preview_widgets(monkeypatch)
    errors = []
    monkeypatch.setattr(desktop.messagebox, "showerror", lambda *args, **kwargs: errors.append(args))
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)

    result = app._show_verified_media_preview(
        {
            "stored_path": str(source),
            "name": source.name,
            "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "mime_type": "image/gif",
        },
        parent=object(),
    )

    assert result is True
    assert any("فریم نخست" in str(label.kwargs.get("text", "")) for label in labels)
    assert errors == []


def test_embedded_preview_uses_windows_viewer_for_pdf(tmp_path, monkeypatch):
    import hashlib

    source = tmp_path / "guide.pdf"
    payload = b"%PDF-1.4\\n% verified preview fallback"
    source.write_bytes(payload)
    windows, _labels, _photo = _fake_preview_widgets(monkeypatch)
    opened = []
    monkeypatch.setattr(desktop.os, "startfile", lambda path: opened.append(path), raising=False)
    errors = []
    monkeypatch.setattr(desktop.messagebox, "showerror", lambda *args, **kwargs: errors.append(args))
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)

    result = app._show_verified_media_preview(
        {
            "stored_path": str(source),
            "name": source.name,
            "size_bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "mime_type": "application/pdf",
        },
        parent=object(),
    )

    assert result is True
    assert windows == []
    assert opened == [str(source.resolve())]
    assert errors == []


def test_embedded_image_decoder_supports_jpeg_and_webp():
    from io import BytesIO
    from PIL import Image

    for image_format, mime_type in (("JPEG", "image/jpeg"), ("WEBP", "image/webp")):
        if image_format == "WEBP" and Image.registered_extensions().get(".webp") != "WEBP":
            continue
        stream = BytesIO()
        Image.new("RGB", (24, 18), (120, 40, 210)).save(stream, format=image_format)
        preview, original_size, frame_count = desktop._decode_embedded_image_preview(
            stream.getvalue(), mime_type
        )
        try:
            assert original_size == (24, 18)
            assert preview.size == (24, 18)
            assert frame_count == 1
        finally:
            preview.close()


def test_embedded_image_preview_rejects_excessive_pixel_dimensions():
    from io import BytesIO
    from PIL import Image

    stream = BytesIO()
    Image.new("RGB", (3500, 3500), "white").save(stream, format="PNG")
    try:
        desktop._decode_embedded_image_preview(stream.getvalue(), "image/png")
    except ValueError as exc:
        assert "۱۲ مگاپیکسل" in str(exc)
    else:
        raise AssertionError("Oversized decoded image dimensions must be rejected.")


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


def test_desktop_eitaayar_send_call_sites_are_confined_to_approved_publication():
    source = Path(desktop.__file__).read_text(encoding="utf-8")
    syntax = ast.parse(source)
    send_calls = [
        node for node in ast.walk(syntax)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in {"send_message", "send_file"}
    ]
    method = next(
        node for node in ast.walk(syntax)
        if isinstance(node, ast.FunctionDef)
        and node.name == "_publish_approved_eitaayar"
    )
    assert len(send_calls) == 2
    assert all(method.lineno <= call.lineno <= method.end_lineno for call in send_calls)
    method_source = ast.get_source_segment(source, method)
    assert method_source.index("OUTBOUND_PUBLICATION_ENABLED") < method_source.index("claim_eitaayar_publication")
    assert method_source.index("claim_eitaayar_publication") < method_source.index("send_message")
    assert method_source.index("claim_eitaayar_publication") < method_source.index("send_file")


def test_immediate_publication_handler_requires_approval_and_one_shot_claim():
    import inspect

    source = inspect.getsource(desktop.VitrinApp._publish_approved_eitaayar)
    assert "_require_verified_eitaayar_channel" in source
    assert "claim_eitaayar_publication" in source
    assert "verify_approval_payload" in source
    assert "Thread(" in source
    assert "send_message" in source
    assert "send_file" in source

def test_owner_approval_handler_rechecks_channel_attestation_before_state_transition():
    import inspect

    source = inspect.getsource(desktop.VitrinApp._popup_decide)
    guard = source.index("_require_verified_eitaayar_channel")
    transition = source.index("self.store.decide_approval")
    assert guard < transition
