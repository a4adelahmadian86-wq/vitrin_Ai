from types import SimpleNamespace
import hashlib

import pytest

from vitrin_ai import desktop


@pytest.mark.parametrize("public_channel_found", [True, False])
def test_eitaayar_connection_marks_verified_only_after_getme_and_public_page(
    monkeypatch, public_channel_found
):
    settings = {}
    status = []

    class Store:
        def set_setting(self, key, value):
            settings[key] = value

        def get_setting(self, key, default=""):
            return settings.get(key, default)

    class TokenStore:
        path = SimpleNamespace(is_file=lambda: True)

        def load(self):
            return "local-token"

    class FakeClient:
        @staticmethod
        def validate_chat_id(value):
            return value.strip().lstrip("@")

        def __init__(self, token):
            assert token == "local-token"

        def get_me(self):
            return SimpleNamespace(first_name="Vitrin Bot", username="vitrin_bot", bot_id=10)

    class FakeReader:
        def fetch(self, username, *, max_pages):
            assert username == "my_channel"
            assert max_pages == 1
            if not public_channel_found:
                raise desktop.PublicChannelError("صفحه عمومی کانال پیدا نشد.")
            return SimpleNamespace(username=username, posts=[object()])

    class ImmediateThread:
        def __init__(self, *, target, daemon):
            self.target = target
            self.daemon = daemon

        def start(self):
            self.target()

    class Root:
        def after(self, delay, callback):
            callback()

    class Status:
        def configure(self, **kwargs):
            status.append(kwargs["text"])

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    settings.update({"eitaayar_channel_id": "my_channel", "eitaayar_verification_revision": "1"})
    app.save_eitaayar_settings = lambda: True
    app.eitaayar_token_store = TokenStore()
    app.eitaayar_channel_var = SimpleNamespace(get=lambda: "@my_channel")
    app.store = Store()
    app.root = Root()
    app.eitaayar_status = Status()
    app._refresh_eitaayar_channel_status = lambda: None

    monkeypatch.setattr(desktop, "EitaaYarClient", FakeClient)
    monkeypatch.setattr(desktop, "PublicEitaaChannelReader", FakeReader)
    monkeypatch.setattr(desktop.threading, "Thread", ImmediateThread)

    app.test_eitaayar_connection()

    expected = "my_channel" if public_channel_found else ""
    assert settings["eitaayar_verified_channel"] == ""
    assert settings["eitaayar_verified_revision"] == ""
    assert settings["eitaayar_verified_token_sha256"] == ""
    assert settings["eitaayar_diagnostic_channel"] == expected
    assert settings["eitaayar_diagnostic_revision"] == ("1" if public_channel_found else "")
    assert settings["eitaayar_diagnostic_token_sha256"] == (
        hashlib.sha256(b"local-token").hexdigest() if public_channel_found else ""
    )
    assert status
    if public_channel_found:
        assert "نوع مقصد API" in status[-1]
        assert "در این نسخه انتشار متن و فایل غیرفعال است" in status[-1]
        assert "تأیید نهایی هر پست" not in status[-1]
    else:
        assert "صفحه عمومی کانال پیدا نشد" in status[-1]


@pytest.mark.parametrize("channel_input", [" my_channel", "my_channel ", "\\tmy_channel", "@my_channel "])
def test_saving_eitaayar_settings_rejects_noncanonical_whitespace(monkeypatch, channel_input):
    settings = {}

    class Store:
        def set_setting(self, key, value):
            settings[key] = value

        def get_setting(self, key, default=""):
            return settings.get(key, default)

    class TokenStore:
        path = SimpleNamespace(is_file=lambda: True)

    class Status:
        def configure(self, **kwargs):
            pass

    errors = []
    monkeypatch.setattr(desktop.messagebox, "showerror", lambda *args, **kwargs: errors.append(args))
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = None
    app.eitaayar_channel_var = SimpleNamespace(get=lambda: channel_input)
    app.eitaayar_token_var = SimpleNamespace(get=lambda: "")
    app.eitaayar_token_store = TokenStore()
    app.store = Store()
    app.eitaayar_status = Status()

    assert app.save_eitaayar_settings() is False
    assert "eitaayar_channel_id" not in settings
    assert errors


def test_saving_eitaayar_settings_invalidates_previous_channel_verification():
    settings = {}

    class Store:
        def set_setting(self, key, value):
            settings[key] = value

        def get_setting(self, key, default=""):
            return settings.get(key, default)

    class TokenStore:
        path = SimpleNamespace(is_file=lambda: True)

    class Status:
        def configure(self, **kwargs):
            pass

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = None
    app.eitaayar_channel_var = SimpleNamespace(get=lambda: "@my_channel")
    app.eitaayar_token_var = SimpleNamespace(get=lambda: "")
    app.eitaayar_token_store = TokenStore()
    app.store = Store()
    app.eitaayar_status = Status()

    assert app.save_eitaayar_settings() is True
    assert settings["eitaayar_channel_id"] == "my_channel"
    assert settings["eitaayar_verified_channel"] == ""
    assert settings["eitaayar_verification_revision"] == "1"
    assert settings["eitaayar_verified_revision"] == ""
    assert settings["eitaayar_verified_token_sha256"] == ""


def test_saving_eitaayar_settings_clears_publication_attestation_while_sends_disabled():
    settings = {
        "eitaayar_attested_channel": "old_channel",
        "eitaayar_attested_revision": "4",
        "eitaayar_attested_token_sha256": "old-fingerprint",
    }

    class Store:
        def set_setting(self, key, value):
            settings[key] = value

        def get_setting(self, key, default=""):
            return settings.get(key, default)

    class TokenStore:
        path = SimpleNamespace(is_file=lambda: True)
        def load(self):
            return "local-token"

    class Status:
        def configure(self, **kwargs):
            pass

    attestation = {"value": True}
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = None
    app.eitaayar_channel_var = SimpleNamespace(get=lambda: "@my_channel")
    app.eitaayar_token_var = SimpleNamespace(get=lambda: "")
    app.eitaayar_channel_attestation_var = SimpleNamespace(
        get=lambda: attestation["value"],
        set=lambda value: attestation.update(value=value),
    )
    app.eitaayar_token_store = TokenStore()
    app.store = Store()
    app.eitaayar_status = Status()
    app._refresh_eitaayar_channel_status = lambda: None

    assert desktop.EitaaYarClient.OUTBOUND_PUBLICATION_ENABLED is False
    assert app.save_eitaayar_settings() is True
    assert settings["eitaayar_channel_id"] == "my_channel"
    assert settings["eitaayar_attested_channel"] == ""
    assert settings["eitaayar_attested_revision"] == ""
    assert settings["eitaayar_attested_token_sha256"] == ""
    assert settings["eitaayar_diagnostic_channel"] == ""
    assert attestation["value"] is False


def test_editing_channel_or_token_field_clears_uncommitted_attestation():
    values = {"value": True}
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.eitaayar_channel_attestation_var = SimpleNamespace(
        get=lambda: values["value"],
        set=lambda value: values.update(value=value),
    )

    app._clear_eitaayar_attestation_after_edit()
    assert values["value"] is False


@pytest.mark.parametrize(
    ("token_saved", "configured", "verified", "requested", "attested"),
    [
        (True, "my_channel", "my_channel", "@my_channel", True),
        (True, "my_channel", "my_channel", "@my_channel", False),
        (True, "my_channel", "", "@my_channel", True),
        (True, "other_channel", "my_channel", "@my_channel", True),
        (True, "my_channel ", "my_channel", "@my_channel", True),
        (True, "my_channel", "my_channel ", "@my_channel", True),
        (False, "my_channel", "my_channel", "@my_channel", True),
    ],
)
def test_publication_requires_matching_diagnostic_and_owner_channel_attestation(
    token_saved, configured, verified, requested, attested
):
    from vitrin_ai.eitaayar import EitaaYarError

    settings = {
        "eitaayar_channel_id": configured,
        "eitaayar_diagnostic_channel": verified,
        "eitaayar_verification_revision": "1",
        "eitaayar_diagnostic_revision": "1" if verified == "my_channel" else "",
        "eitaayar_diagnostic_token_sha256": hashlib.sha256(b"local-token").hexdigest()
        if verified == "my_channel" else "",
        "eitaayar_attested_channel": "my_channel" if attested else "",
        "eitaayar_attested_revision": "1" if attested else "",
        "eitaayar_attested_token_sha256": hashlib.sha256(b"local-token").hexdigest()
        if attested else "",
    }
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.store = SimpleNamespace(
        get_setting=lambda key, default="": settings.get(key, default)
    )
    app.eitaayar_token_store = SimpleNamespace(
        path=SimpleNamespace(is_file=lambda: token_saved),
        load=lambda: "local-token",
    )

    if token_saved and configured == "my_channel" and verified == "my_channel" and attested:
        assert app._require_verified_eitaayar_channel(requested) == "my_channel"
    else:
        with pytest.raises(EitaaYarError):
            app._require_verified_eitaayar_channel(requested)


def test_invalid_saved_channel_does_not_crash_verification_status():
    settings = {
        "eitaayar_channel_id": " my_channel ",
        "eitaayar_diagnostic_channel": "my_channel",
        "eitaayar_verification_revision": "1",
        "eitaayar_diagnostic_revision": "1",
        "eitaayar_diagnostic_token_sha256": hashlib.sha256(b"local-token").hexdigest(),
    }
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.store = SimpleNamespace(get_setting=lambda key, default="": settings.get(key, default))
    app.eitaayar_token_store = SimpleNamespace(
        path=SimpleNamespace(is_file=lambda: True),
        load=lambda: "local-token",
    )

    assert app._eitaayar_verification_is_current(" my_channel ") is False


def test_verified_channel_is_invalidated_if_saved_token_changes():
    import hashlib
    from vitrin_ai.eitaayar import EitaaYarError

    settings = {
        "eitaayar_channel_id": "my_channel",
        "eitaayar_diagnostic_channel": "my_channel",
        "eitaayar_verification_revision": "3",
        "eitaayar_diagnostic_revision": "3",
        "eitaayar_diagnostic_token_sha256": hashlib.sha256(b"old-token").hexdigest(),
    }
    token = {"value": "new-token"}
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.store = SimpleNamespace(get_setting=lambda key, default="": settings.get(key, default))
    app.eitaayar_token_store = SimpleNamespace(
        path=SimpleNamespace(is_file=lambda: True),
        load=lambda: token["value"],
    )
    with pytest.raises(EitaaYarError, match="بررسی بدون ارسال"):
        app._require_verified_eitaayar_channel("@my_channel")


def test_stale_no_send_result_cannot_restore_verification_after_settings_save(monkeypatch):
    settings = {
        "eitaayar_channel_id": "my_channel",
        "eitaayar_verification_revision": "1",
    }
    callbacks = []
    status = []

    class Store:
        def get_setting(self, key, default=""):
            return settings.get(key, default)

        def set_setting(self, key, value):
            settings[key] = value

    class TokenStore:
        path = SimpleNamespace(is_file=lambda: True)

        def load(self):
            return "local-token"

    class FakeClient:
        @staticmethod
        def validate_chat_id(value):
            return value.strip().lstrip("@")

        def __init__(self, token):
            assert token == "local-token"

        def get_me(self):
            return SimpleNamespace(username="vitrin_bot", bot_id=10)

    class FakeReader:
        def fetch(self, username, *, max_pages):
            return SimpleNamespace(username=username, posts=[object()])

    class QueuedThread:
        def __init__(self, *, target, daemon):
            self.target = target

        def start(self):
            self.target()

    class Root:
        def after(self, delay, callback):
            callbacks.append(callback)

    class Status:
        def configure(self, **kwargs):
            status.append(kwargs["text"])

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.save_eitaayar_settings = lambda: True
    app.eitaayar_token_store = TokenStore()
    app.eitaayar_channel_var = SimpleNamespace(get=lambda: "@my_channel")
    app.store = Store()
    app.root = Root()
    app.eitaayar_status = Status()
    app._refresh_eitaayar_channel_status = lambda: None

    monkeypatch.setattr(desktop, "EitaaYarClient", FakeClient)
    monkeypatch.setattr(desktop, "PublicEitaaChannelReader", FakeReader)
    monkeypatch.setattr(desktop.threading, "Thread", QueuedThread)

    app.test_eitaayar_connection()
    assert callbacks

    # Simulate saving replacement settings while the old network check is in flight.
    settings["eitaayar_verification_revision"] = "2"
    settings["eitaayar_verified_channel"] = ""
    settings["eitaayar_verified_revision"] = ""
    settings["eitaayar_verified_token_sha256"] = ""
    callbacks[0]()

    assert settings["eitaayar_verified_channel"] == ""
    assert settings["eitaayar_verified_revision"] == ""
    assert settings["eitaayar_verified_token_sha256"] == ""
    assert settings["eitaayar_diagnostic_channel"] == ""
    assert settings["eitaayar_diagnostic_revision"] == ""
    assert settings["eitaayar_diagnostic_token_sha256"] == ""
    assert "نتیجه قدیمی نادیده گرفته شد" in status[-1]


def test_scheduled_dispatch_stops_before_channel_or_token_access_without_owner_approval():
    item = {
        "id": "schedule-1",
        "status": "planned",
        "publication_state": "ready",
        "owner_approved": 0,
    }
    messages = []

    class Status:
        def configure(self, **kwargs):
            messages.append(kwargs["text"])

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.operations = SimpleNamespace(
        get_content_calendar_item=lambda schedule_id: item
    )
    app.mission_status = Status()
    def unexpected_channel_check(value):
        raise AssertionError("Channel verification must not run.")

    app._require_verified_eitaayar_channel = unexpected_channel_check
    app._dispatch_scheduled_content("schedule-1")

    assert messages
    assert "تأیید صریح مالک" in messages[-1]


def test_scheduled_dispatch_never_starts_network_worker_while_eitaayar_sends_disabled(monkeypatch):
    item = {
        "id": "schedule-disabled",
        "status": "planned",
        "publication_state": "ready",
        "owner_approved": 1,
        "destination": "my_channel",
        "title": "پست بازبینی‌شده",
    }
    transitions = []
    failures = []
    workers = []
    messages = []

    class Operations:
        def get_content_calendar_item(self, schedule_id):
            return item

        def begin_scheduled_publication(self, schedule_id):
            transitions.append(schedule_id)
            return True

        def fail_scheduled_publication(self, schedule_id, error, *, ambiguous):
            failures.append((schedule_id, error, ambiguous))

    class Status:
        def configure(self, **kwargs):
            messages.append(kwargs["text"])

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.operations = Operations()
    app.mission_status = Status()
    app._scheduled_publications_running = set()

    monkeypatch.setattr(
        desktop.threading, "Thread",
        lambda **kwargs: workers.append(kwargs),
    )

    app._dispatch_scheduled_content(item["id"])

    assert transitions == ["schedule-disabled"]
    assert len(failures) == 1
    assert failures[0][0] == "schedule-disabled"
    assert failures[0][2] is False
    assert "هیچ درخواست شبکه‌ای ارسال نشد" in failures[0][1]
    assert workers == []
    assert "انتشار زمان‌بندی‌شده در این نسخه غیرفعال است" in messages[-1]
