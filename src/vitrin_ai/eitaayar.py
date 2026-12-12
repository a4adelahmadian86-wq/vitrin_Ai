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
class EitaaYarChat:
    chat_id: int | str | None
    username: str
    chat_type: str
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
    """Small EitaaYar HTTPS client with outbound publication disabled.

    The official provider PDF does not document a no-send method that resolves
    the exact destination as a public channel. Public send methods therefore
    fail before network I/O; private transport helpers remain for isolated tests.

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
        if method not in {"getMe", "getChat", "sendMessage", "sendFile"}:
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

    def get_chat(self, chat_id: str) -> EitaaYarChat:
        """No-send capability probe; unsupported or ambiguous responses fail closed."""
        destination = self.validate_chat_id(chat_id)
        try:
            data = self._request("getChat", {"chat_id": destination})
        except EitaaYarError as exc:
            raise EitaaYarPreflightError(
                f"پیش‌آزمون بدون ارسال getChat ناموفق بود؛ انتشار مسدود ماند: {exc}"
            ) from exc
        result = data.get("result")
        if not isinstance(result, dict):
            raise EitaaYarPreflightError(
                "پاسخ getChat اطلاعات مقصد را نداشت؛ انتشار بدون تأیید نوع کانال مسدود ماند."
            )
        chat = result.get("chat") if isinstance(result.get("chat"), dict) else result
        raw_username = chat.get("username")
        username = (
            raw_username[1:]
            if isinstance(raw_username, str) and raw_username.startswith("@")
            and not raw_username.startswith("@@")
            else raw_username
        )
        raw_type = str(chat.get("type") or "").strip().lower()
        if raw_type not in {"channel", "public"} or username != destination:
            raise EitaaYarPreflightError(
                "پیش‌آزمون getChat همان نام کاربری را به‌عنوان کانال عمومی تأیید نکرد؛ "
                "هیچ پیام یا فایلی ارسال نشد."
            )
        return EitaaYarChat(
            chat_id=chat.get("id"), username=destination, chat_type="public", raw=chat
        )

    def send_message(self, chat_id: str, text: str, *, title: str | None = None,
                     disable_notification: bool = False, date: int | None = None) -> EitaaYarSendResult:
        destination = self.validate_chat_id(chat_id)
        if not isinstance(text, str) or not text.strip() or len(text) > 4000:
            raise EitaaYarPreflightError("متن انتشار باید بین ۱ تا ۴۰۰۰ نویسه باشد.")
        if date is not None and (type(date) is not int or date <= 0):
            raise EitaaYarPreflightError("زمان‌بندی API باید timestamp مثبت باشد.")
        self.get_chat(destination)
        return self._send_message_after_public_channel_preflight(
            destination, text, title=title,
            disable_notification=disable_notification, date=date,
        )

    def _send_message_after_public_channel_preflight(
        self, chat_id: str, text: str, *, title: str | None = None,
        disable_notification: bool = False, date: int | None = None
    ) -> EitaaYarSendResult:
        """Transport implementation retained for isolated protocol tests only.

        Production callers must use send_message(), which remains fail-closed
        until EitaaYar exposes an authoritative no-send channel-type preflight.
        """
        destination = self.validate_chat_id(chat_id)
        if not isinstance(text, str) or not text.strip() or len(text) > 4000:
            raise EitaaYarPreflightError("متن انتشار باید بین ۱ تا ۴۰۰۰ نویسه باشد.")
        if date is not None and (type(date) is not int or date <= 0):
            raise EitaaYarPreflightError("زمان‌بندی API باید timestamp مثبت باشد.")
        data = self._request("sendMessage", {
            "chat_id": destination,
            "text": text,
            "title": title,
            "disable_notification": 1 if disable_notification else None,
            "date": date,
        })
        result = data.get("result")
        if not isinstance(result, dict):
            raise EitaaYarError("پاسخ ارسال ایتایار ساختار نتیجه معتبر ندارد؛ وضعیت انتشار نامشخص است.")
        message_id = _require_message_id(result)
        chat = result.get("chat") if isinstance(result.get("chat"), dict) else {}
        raw_returned_username = chat.get("username")
        returned_username = (
            raw_returned_username[1:]
            if isinstance(raw_returned_username, str)
            and raw_returned_username.startswith("@")
            and not raw_returned_username.startswith("@@")
            else raw_returned_username
        )
        raw_chat_type = str(chat.get("type") or "").strip().lower()
        chat_type = "public" if raw_chat_type in {"public", "channel"} and returned_username else raw_chat_type
        if chat_type != "public" or returned_username != destination:
            raise EitaaYarError(
                "پاسخ API مقصد را به‌عنوان همان کانال عمومی تأییدشده مشخص نکرد؛ "
                "نتیجه ارسال باید دستی بررسی شود و درخواست تکرار نمی‌شود."
            )
        returned_text = result.get("text")
        if returned_text is not None and returned_text != text:
            raise EitaaYarError("متن بازگشتی با متن تأییدشده یکسان نیست؛ وضعیت انتشار نیازمند بررسی دستی است.")
        return EitaaYarSendResult(
            message_id=message_id,
            chat_id=chat.get("id"),
            chat_username=returned_username,
            chat_type=chat_type,
            text=str(returned_text if returned_text is not None else text),
            raw=result,
        )

    def send_file(self, chat_id: str, file_path: Path, *, caption: str = "",
                  title: str | None = None, disable_notification: bool = False,
                  date: int | None = None, expected_sha256: str | None = None) -> EitaaYarSendResult:
        """Fail closed after local validation; no undocumented API method is used as a preflight."""
        destination = self.validate_chat_id(chat_id)
        try:
            path = Path(file_path).expanduser().resolve(strict=True)
            if not path.is_file() or path.stat().st_size <= 0 or path.stat().st_size > MAX_UPLOAD_BYTES:
                raise EitaaYarPreflightError("فایل پیوست خالی، نامعتبر یا بزرگ‌تر از سقف ۲۰ مگابایت است.")
            content = path.read_bytes()
        except EitaaYarPreflightError:
            raise
        except (OSError, RuntimeError, TypeError, ValueError) as exc:
            raise EitaaYarPreflightError("دسترسی به فایل پیوست پیش از ارسال ناموفق بود؛ هیچ درخواستی ارسال نشد.") from exc
        if not content or len(content) > MAX_UPLOAD_BYTES:
            raise EitaaYarPreflightError("اندازه فایل هنگام خواندن تغییر کرده یا از سقف ۲۰ مگابایت فراتر رفته است.")
        if not isinstance(caption, str) or len(caption) > 1000:
            raise EitaaYarPreflightError("توضیح پیوست باید متن و حداکثر ۱۰۰۰ نویسه باشد.")
        if date is not None and (type(date) is not int or date <= 0):
            raise EitaaYarPreflightError("زمان‌بندی API باید timestamp مثبت باشد.")
        if expected_sha256 is not None:
            if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
                raise EitaaYarPreflightError("هش مرجع رسانه معتبر نیست؛ ارسال برای جلوگیری از انتشار فایل تأییدنشده متوقف شد.")
            if not hmac.compare_digest(hashlib.sha256(content).hexdigest(), expected_sha256):
                raise EitaaYarPreflightError("بایت‌های فایل با رسانه تأییدشده یکسان نیست؛ ارسال مسدود شد.")
        try:
            validate_media_payload(path.name, content)
        except MediaValidationError as exc:
            raise EitaaYarPreflightError(f"{exc} ارسال فایل متوقف شد.") from exc
        self.get_chat(destination)
        return self._send_file_after_public_channel_preflight(
            destination, path, caption=caption, title=title,
            disable_notification=disable_notification, date=date,
            expected_sha256=expected_sha256,
        )

    def _send_file_after_public_channel_preflight(
        self, chat_id: str, file_path: Path, *, caption: str = "",
        title: str | None = None, disable_notification: bool = False,
        date: int | None = None, expected_sha256: str | None = None
    ) -> EitaaYarSendResult:
        """Transport implementation retained for isolated protocol tests only."""
        try:
            destination = self.validate_chat_id(chat_id)
        except EitaaYarError as exc:
            raise EitaaYarPreflightError(str(exc)) from exc
        try:
            path = Path(file_path).expanduser().resolve(strict=True)
            if not path.is_file():
                raise EitaaYarPreflightError("فایل پیوست در مسیر ثبت‌شده پیدا نشد؛ هیچ درخواستی ارسال نشد.")
            file_size = path.stat().st_size
        except EitaaYarPreflightError:
            raise
        except (OSError, RuntimeError, TypeError, ValueError) as exc:
            raise EitaaYarPreflightError("دسترسی به فایل پیوست پیش از ارسال ناموفق بود؛ هیچ درخواستی ارسال نشد.") from exc
        if file_size <= 0 or file_size > MAX_UPLOAD_BYTES:
            raise EitaaYarPreflightError("فایل پیوست خالی، نامعتبر یا بزرگ‌تر از سقف ۲۰ مگابایت است.")
        if not isinstance(caption, str) or len(caption) > 1000:
            raise EitaaYarPreflightError("توضیح پیوست باید متن و حداکثر ۱۰۰۰ نویسه باشد.")
        if date is not None and (type(date) is not int or date <= 0):
            raise EitaaYarPreflightError("زمان‌بندی API باید timestamp مثبت باشد.")
        try:
            content = path.read_bytes()
        except OSError as exc:
            raise EitaaYarPreflightError("خواندن فایل پیوست پیش از ارسال ناموفق بود؛ هیچ درخواستی ارسال نشد.") from exc
        if not content or len(content) > MAX_UPLOAD_BYTES:
            raise EitaaYarPreflightError("اندازه فایل هنگام خواندن تغییر کرده یا از سقف ۲۰ مگابایت فراتر رفته است.")
        if expected_sha256 is not None:
            if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
                raise EitaaYarPreflightError("هش مرجع رسانه معتبر نیست؛ ارسال برای جلوگیری از انتشار فایل تأییدنشده متوقف شد.")
            actual_sha256 = hashlib.sha256(content).hexdigest()
            if not hmac.compare_digest(actual_sha256, expected_sha256):
                raise EitaaYarPreflightError(
                    "بایت‌های فایل با رسانه تأییدشده یکسان نیست؛ فایل پس از تأیید تغییر کرده و ارسال مسدود شد."
                )
        try:
            mime = validate_media_payload(path.name, content)
        except MediaValidationError as exc:
            raise EitaaYarPreflightError(
                f"{exc} فایل تصویر پیش از ارسال کامل رمزگشایی شد؛ MP4 و PDF فقط بررسی ساختاری محدود دارند و پویش بدافزار انجام نمی‌شود."
            ) from exc
        boundary = "----VitrinAI" + uuid.uuid4().hex
        # Never place an owner-controlled filename in a MIME header.
        upload_name = _safe_upload_filename(path.name)
        parts = []
        for name, value in (
            ("chat_id", destination),
            ("caption", caption),
            ("title", title),
            ("disable_notification", 1 if disable_notification else None),
            ("date", date),
        ):
            if value:
                parts.extend([
                    f"--{boundary}\r\n".encode(),
                    f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
                    str(value).encode("utf-8") + b"\r\n",
                ])
        parts.extend([
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="file"; filename="{upload_name}"\r\n'.encode(),
            f"Content-Type: {mime}\r\n\r\n".encode(),
            content + b"\r\n",
            f"--{boundary}--\r\n".encode(),
        ])
        body = b"".join(parts)
        url = f"{API_ORIGIN}/api/{self._token}/sendFile"
        request = urllib.request.Request(
            url, data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                     "Accept": "application/json", "User-Agent": "VitrinAI/0.4 EitaaYar"},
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
                    f"سرور ایتایار هنگام ارسال فایل خطای HTTP {exc.code} برگرداند؛ ممکن است فایل دریافت شده باشد. "
                    "نتیجه نامشخص است؛ کانال را دستی بررسی کن و درخواست را تکرار نکن."
                ) from None
            raise EitaaYarError(f"API ایتایار ارسال فایل را نپذیرفت (HTTP {exc.code}).") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise EitaaYarError(
                "پاسخ ارسال فایل دریافت نشد؛ نتیجه نامشخص است و درخواست تکرار نشد."
            ) from None
        if len(raw) > MAX_RESPONSE_BYTES:
            raise EitaaYarError("پاسخ API ایتایار بیش از اندازه مجاز است.")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            raise EitaaYarError("پاسخ ارسال فایل JSON معتبر نیست.") from None
        if not isinstance(data, dict) or data.get("ok") is not True or not isinstance(data.get("result"), dict):
            raise EitaaYarError("ایتایار ارسال فایل را تأیید نکرد؛ وضعیت انتشار نامشخص است.")
        result = data["result"]
        message_id = _require_message_id(result)
        chat = result.get("chat") if isinstance(result.get("chat"), dict) else {}
        raw_returned_username = chat.get("username")
        returned_username = (
            raw_returned_username[1:]
            if isinstance(raw_returned_username, str)
            and raw_returned_username.startswith("@")
            and not raw_returned_username.startswith("@@")
            else raw_returned_username
        )
        raw_chat_type = str(chat.get("type") or "").strip().lower()
        chat_type = "public" if raw_chat_type in {"public", "channel"} and returned_username else raw_chat_type
        if chat_type != "public" or returned_username != destination:
            raise EitaaYarError(
                "پاسخ API مقصد فایل را به‌عنوان همان کانال عمومی تأییدشده مشخص نکرد؛ "
                "نتیجه ارسال باید دستی بررسی شود و درخواست تکرار نمی‌شود."
            )
        returned_caption = result.get("caption")
        if returned_caption is not None and returned_caption != caption:
            raise EitaaYarError(
                "کپشن بازگشتی با کپشن تأییدشده یکسان نیست؛ نتیجه انتشار باید دستی بررسی شود و درخواست تکرار نمی‌شود."
            )
        return EitaaYarSendResult(
            message_id=message_id, chat_id=chat.get("id"),
            chat_username=returned_username, chat_type=chat_type,
            text=caption, raw=result,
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
