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
    ("token_saved", "channel", "verified", "attested", "expected"),
    [
        (False, "@vitrin_Ai", "@vitrin_Ai", False, "توکن ایتایار هنوز"),
        (True, "", "", False, "نام کاربری عمومی کانال"),
        (True, "@vitrin_Ai", "", False, "ابتدا بررسی بدون ارسال"),
        (True, "@vitrin_Ai", "@vitrin_Ai", False, "در این نسخه ارسال متن و فایل ایتایار غیرفعال است"),
        (True, "@vitrin_Ai", "@vitrin_Ai", True, "در این نسخه ارسال متن و فایل ایتایار غیرفعال است"),
    ],
)
def test_channel_connection_status_reports_diagnostic_and_attestation_state(
    token_saved, channel, verified, attested, expected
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
        "eitaayar_attested_channel": channel.lstrip("@") if attested else "",
        "eitaayar_attested_revision": "1" if attested else "",
        "eitaayar_attested_token_sha256": (
            hashlib.sha256(b"local-token").hexdigest() if attested else ""
        ),
    })
    app.eitaayar_token_store = SimpleNamespace(
        path=SimpleNamespace(is_file=lambda: token_saved),
        load=lambda: "local-token",
    )
    app.eitaayar_channel_attestation_var = SimpleNamespace(get=lambda: attested)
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
