from types import SimpleNamespace
import hashlib

import pytest

from vitrin_ai import desktop


@pytest.mark.parametrize("public_channel_found", [True, False])
def test_eitaayar_connection_verifies_public_channel_before_enabling_publication(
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

    monkeypatch.setattr(desktop, "EitaaYarClient", FakeClient)
    monkeypatch.setattr(desktop, "PublicEitaaChannelReader", FakeReader)
    monkeypatch.setattr(desktop.threading, "Thread", ImmediateThread)

    app.test_eitaayar_connection()

    expected = "my_channel" if public_channel_found else ""
    assert settings["eitaayar_verified_channel"] == expected
    if public_channel_found:
        assert settings["eitaayar_verified_revision"] == "1"
        assert settings["eitaayar_verified_token_sha256"] == hashlib.sha256(b"local-token").hexdigest()
    assert status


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


@pytest.mark.parametrize(
    ("token_saved", "configured", "verified", "requested", "should_pass"),
    [
        (True, "my_channel", "my_channel", "@my_channel", True),
        (True, "my_channel", "", "@my_channel", False),
        (True, "other_channel", "my_channel", "@my_channel", False),
        (True, "my_channel ", "my_channel", "@my_channel", False),
        (True, "my_channel", "my_channel ", "@my_channel", False),
        (False, "my_channel", "my_channel", "@my_channel", False),
    ],
)
def test_scheduled_publication_requires_matching_no_send_channel_verification(
    token_saved, configured, verified, requested, should_pass
):
    from vitrin_ai.eitaayar import EitaaYarError

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    settings = {
        "eitaayar_channel_id": configured,
        "eitaayar_verified_channel": verified,
        "eitaayar_verification_revision": "1",
        "eitaayar_verified_revision": "1",
        "eitaayar_verified_token_sha256": hashlib.sha256(b"local-token").hexdigest(),
    }
    app.store = SimpleNamespace(
        get_setting=lambda key, default="": settings.get(key, default)
    )
    app.eitaayar_token_store = SimpleNamespace(
        path=SimpleNamespace(is_file=lambda: token_saved),
        load=lambda: "local-token",
    )

    if should_pass:
        assert app._require_verified_eitaayar_channel(requested) == "my_channel"
    else:
        with pytest.raises(EitaaYarError):
            app._require_verified_eitaayar_channel(requested)



def test_invalid_saved_channel_does_not_crash_verification_status():
    settings = {
        "eitaayar_channel_id": " my_channel ",
        "eitaayar_verified_channel": "my_channel",
        "eitaayar_verification_revision": "1",
        "eitaayar_verified_revision": "1",
        "eitaayar_verified_token_sha256": hashlib.sha256(b"local-token").hexdigest(),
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
        "eitaayar_verified_channel": "my_channel",
        "eitaayar_verification_revision": "3",
        "eitaayar_verified_revision": "3",
        "eitaayar_verified_token_sha256": hashlib.sha256(b"old-token").hexdigest(),
    }
    token = {"value": "new-token"}
    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.store = SimpleNamespace(get_setting=lambda key, default="": settings.get(key, default))
    app.eitaayar_token_store = SimpleNamespace(
        path=SimpleNamespace(is_file=lambda: True),
        load=lambda: token["value"],
    )
    with pytest.raises(EitaaYarError, match="توکن و مقصد فعلی"):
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
    assert "نتیجه قدیمی نادیده گرفته شد" in status[-1]
