from __future__ import annotations

import hashlib
import hmac
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .media import MediaValidationError, validate_media_payload


API_ORIGIN = "https://eitaayar.ir"
MAX_RESPONSE_BYTES = 1_000_000
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
_TOKEN_RE = re.compile(r"^[A-Za-z0-9:_-]{12,512}$")
_CHAT_RE = re.compile(r"^@[A-Za-z0-9_]{3,64}$|^[A-Za-z0-9_]{3,64}$")


class EitaaYarError(RuntimeError):
    """Safe, user-readable EitaaYar API failure."""


class EitaaYarPreflightError(EitaaYarError):
    """Local validation failed before any API request was sent."""


@dataclass(frozen=True)
class EitaaYarBot:
    bot_id: int | str | None
    username: str
    first_name: str
    raw: dict[str, Any]


@dataclass(frozen=True)
class EitaaYarSendResult:
    message_id: int | str
    chat_id: int | str | None
    chat_username: str
    chat_type: str
    text: str
    raw: dict[str, Any]


def _require_message_id(result: dict[str, Any]) -> int | str:
    """Require the documented message identity before reporting a send as accepted."""
    message_id = result.get("message_id")
    if (
        isinstance(message_id, bool)
        or not isinstance(message_id, (int, str))
        or (isinstance(message_id, int) and message_id <= 0)
        or (isinstance(message_id, str) and not message_id.strip())
    ):
        raise EitaaYarError(
            "پاسخ ایتایار شناسه پیام معتبر برنگرداند؛ نتیجه انتشار نامشخص است. "
            "کانال را دستی بررسی کن و درخواست را تکرار نکن."
        )
    return message_id


def _safe_upload_filename(original_name: str) -> str:
    """Return a MIME-safe upload name without trusting user-controlled path text."""
    suffix = Path(original_name).suffix.lower()
    if not re.fullmatch(r"\.[a-z0-9]{1,10}", suffix):
        suffix = ".bin"
    return "attachment" + suffix


class EitaaYarClient:
    """EitaaYar client for documented username-based channel delivery.

    The desktop verifies the exact public Eitaa username and bot identity before
    an owner-approved send. The official API accepts a channel username without
    '@' as chat_id; no undocumented getChat method is used.

    Only the official HTTPS origin is used. Redirects are rejected, credentials
    are never logged, and requests are never retried because a timeout can leave
    the remote send outcome ambiguous.
    """

    def __init__(self, token: str, *, timeout: float = 25.0, opener=None):
        token = self.validate_token(token)
        self._token = token
        self.timeout = timeout
        self._opener = opener or urllib.request.build_opener(_NoRedirect())

    @staticmethod
    def validate_token(token: str) -> str:
        if not isinstance(token, str) or not _TOKEN_RE.fullmatch(token.strip()):
            raise EitaaYarPreflightError("توکن ایتایار معتبر نیست؛ مقدار دریافتی از پنل ایتایار را بررسی کن.")
        return token.strip()

    @staticmethod
    def validate_chat_id(chat_id: str) -> str:
        if not isinstance(chat_id, str) or not _CHAT_RE.fullmatch(chat_id):
            raise EitaaYarPreflightError("برای جلوگیری از پیام خصوصی، فقط نام کاربری عمومی کانال را وارد کن.")
        normalized = chat_id[1:] if chat_id.startswith("@") else chat_id
        if normalized.isdigit():
            raise EitaaYarPreflightError("شناسه عددی پذیرفته نیست؛ فقط نام کاربری عمومی کانال قابل استفاده است.")
        return normalized

    def _request(self, method: str, fields: dict[str, Any] | None = None) -> dict[str, Any]:
        if method not in {"getMe", "sendMessage", "sendFile"}:
            raise EitaaYarPreflightError("متد در این نسخه از اتصال ایتایار مجاز نیست.")
        url = f"{API_ORIGIN}/api/{self._token}/{method}"
        body = urllib.parse.urlencode({
            key: str(value) for key, value in (fields or {}).items() if value is not None
        }).encode("utf-8")
        request = urllib.request.Request(
            url, data=body if method != "getMe" else b"",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
                "User-Agent": "VitrinAI/0.4 EitaaYar",
            },
            method="POST",
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                if response.geturl() != url:
                    raise EitaaYarError("تغییرمسیر API ایتایار رد شد.")
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as exc:
            if 500 <= exc.code <= 599:
                raise EitaaYarError(
                    f"سرور ایتایار خطای HTTP {exc.code} برگرداند؛ ممکن است عملیات پیش از خطا انجام شده باشد. "
                    "نتیجه نامشخص است؛ کانال را دستی بررسی کن و درخواست را تکرار نکن."
                ) from None
            raise EitaaYarError(f"API ایتایار درخواست را نپذیرفت (HTTP {exc.code}).") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise EitaaYarError(
                "پاسخ API ایتایار دریافت نشد؛ نتیجه عملیات نامشخص است و برای جلوگیری از ارسال تکراری، درخواست خودکار تکرار نشد."
            ) from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise EitaaYarError("پاسخ API ایتایار بیش از اندازه مجاز است.")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            raise EitaaYarError("پاسخ API ایتایار JSON معتبر نیست.") from None
        if not isinstance(data, dict) or data.get("ok") is not True:
            raise EitaaYarError("ایتایار عملیات را تأیید نکرد؛ هیچ موفقیتی ثبت نشد.")
        return data

    def get_me(self) -> EitaaYarBot:
        data = self._request("getMe")
        result = data.get("result")
        if not isinstance(result, dict):
            raise EitaaYarError("پاسخ getMe اطلاعات بات را نداشت.")
        return EitaaYarBot(
            bot_id=result.get("id"),
            username=str(result.get("username") or ""),
            first_name=str(result.get("first_name") or ""),
            raw=result,
        )

    def send_message(self, chat_id: str, text: str, *, title: str | None = None,
                     disable_notification: bool = False, date: int | None = None) -> EitaaYarSendResult:
        """Outbound delivery is disabled until a documented no-send channel-type preflight exists."""
        raise EitaaYarPreflightError(
            "انتشار ایتایار در این نسخه غیرفعال است؛ getMe و صفحه عمومی، نوع مقصد API را پیش از ارسال ثابت نمی‌کنند. "
            "هیچ درخواست ارسال انجام نشد."
        )

    def _send_message_after_public_channel_preflight(
        self, chat_id: str, text: str, *, title: str | None = None,
        disable_notification: bool = False, date: int | None = None
    ) -> EitaaYarSendResult:
        """Private transport is also blocked; desktop checks are not an API-level channel-type proof."""
        raise EitaaYarPreflightError(
            "انتشار ایتایار در این نسخه غیرفعال است؛ هیچ درخواست ارسال انجام نشد."
        )

    def send_file(self, chat_id: str, file_path: Path, *, caption: str = "",
                  title: str | None = None, disable_notification: bool = False,
                  date: int | None = None, expected_sha256: str | None = None) -> EitaaYarSendResult:
        """Outbound media delivery is disabled until a documented no-send channel preflight exists."""
        raise EitaaYarPreflightError(
            "انتشار رسانه در ایتایار در این نسخه غیرفعال است؛ هیچ فایل یا درخواستی ارسال نشد."
        )

    def _send_file_after_public_channel_preflight(
        self, chat_id: str, file_path: Path, *, caption: str = "",
        title: str | None = None, disable_notification: bool = False,
        date: int | None = None, expected_sha256: str | None = None
    ) -> EitaaYarSendResult:
        """Private upload transport is blocked as well as the public API method."""
        raise EitaaYarPreflightError(
            "انتشار رسانه در ایتایار در این نسخه غیرفعال است؛ هیچ درخواست یا فایلی ارسال نشد."
        )


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class EitaaYarTokenStore:
    """Encrypts the EitaaYar token for the current Windows user with DPAPI."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def save(self, token: str) -> None:
        value = EitaaYarClient.validate_token(token)
        from .ai_provider import AIProviderError, WindowsDPAPISecretStore
        try:
            encrypted = WindowsDPAPISecretStore._crypt(value.encode("utf-8"), decrypt=False)
        except AIProviderError as exc:
            raise EitaaYarError(str(exc)) from exc
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_bytes(encrypted)
        temporary.replace(self.path)

    def load(self) -> str:
        from .ai_provider import AIProviderError, WindowsDPAPISecretStore
        if not self.path.is_file():
            raise EitaaYarError("توکن ایتایار هنوز در این رایانه ذخیره نشده است.")
        try:
            value = WindowsDPAPISecretStore._crypt(self.path.read_bytes(), decrypt=True).decode("utf-8")
            return EitaaYarClient.validate_token(value)
        except (OSError, UnicodeError, AIProviderError) as exc:
            raise EitaaYarError("توکن ذخیره‌شده قابل بازیابی نیست؛ آن را دوباره ثبت کن.") from exc

    def delete(self) -> None:
        self.path.unlink(missing_ok=True)
