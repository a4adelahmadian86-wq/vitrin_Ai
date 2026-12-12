from types import SimpleNamespace
import hashlib

import pytest

from vitrin_ai.desktop import VitrinApp


class StatusLabel:
    def __init__(self):
        self.text = ""

    def configure(self, *, text):
        self.text = text


class SettingsStore:
    def __init__(self, values):
        self.values = values

    def get_setting(self, key, default=""):
        return self.values.get(key, default)


@pytest.mark.parametrize(
    ("token_saved", "channel", "verified", "expected"),
    [
        (False, "@vitrin_Ai", "@vitrin_Ai", "توکن ایتایار هنوز"),
        (True, "", "", "نام کاربری عمومی کانال"),
        (True, "@vitrin_Ai", "", "انتشار در این نسخه غیرفعال است"),
        (True, "@vitrin_Ai", "@vitrin_Ai", "نوع مقصد API را پیش از ارسال ثابت نمی‌کند"),
    ],
)
def test_channel_connection_status_reports_only_current_username_verification(
    token_saved, channel, verified, expected
):
    app = VitrinApp.__new__(VitrinApp)
    app.store = SettingsStore({
        "eitaayar_channel_id": channel,
        "eitaayar_diagnostic_channel": verified.lstrip("@") if verified else "",
        "eitaayar_verification_revision": "1",
        "eitaayar_diagnostic_revision": "1" if verified == channel and channel else "",
        "eitaayar_diagnostic_token_sha256": (
            hashlib.sha256(b"local-token").hexdigest()
            if verified == channel and channel else ""
        ),
    })
    app.eitaayar_token_store = SimpleNamespace(
        path=SimpleNamespace(is_file=lambda: token_saved),
        load=lambda: "local-token",
    )
    app.channel_connection_status = StatusLabel()

    app._refresh_eitaayar_channel_status()

    assert expected in app.channel_connection_status.text
    assert "secret-token" not in app.channel_connection_status.text


def test_channel_connection_status_is_safe_before_connections_tab_is_built():
    app = VitrinApp.__new__(VitrinApp)
    app._refresh_eitaayar_channel_status()


def test_eitaayar_destination_prefills_from_approved_channel_profile():
    app = VitrinApp.__new__(VitrinApp)
    app.store = SettingsStore({})
    app.operations = SimpleNamespace(
        get_channel_profile=lambda: {"public_channel_username": "vitrin_Ai"}
    )

    assert app._default_eitaayar_channel_id() == "vitrin_Ai"


def test_saved_eitaayar_destination_overrides_channel_profile_default():
    app = VitrinApp.__new__(VitrinApp)
    app.store = SettingsStore({"eitaayar_channel_id": "other_channel"})
    app.operations = SimpleNamespace(
        get_channel_profile=lambda: {"public_channel_username": "vitrin_Ai"}
    )

    assert app._default_eitaayar_channel_id() == "other_channel"
