from __future__ import annotations

import hashlib
import json
import mimetypes
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import __version__


API_ORIGIN = "https://eitaayar.ir"
MAX_RESPONSE_BYTES = 1_000_000
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
_TOKEN_RE = re.compile(r"^[A-Za-z0-9:_-]{12,512}$")
_CHAT_RE = re.compile(r"^@?[A-Za-z0-9_]{3,64}$")


class EitaaYarError(RuntimeError):
    """Safe, user-readable EitaaYar API failure."""


@dataclass(frozen=True)
class EitaaYarBot:
    bot_id: int | str | None
    username: str
    first_name: str
    raw: dict[str, Any]


@dataclass(frozen=True)
class EitaaYarSendResult:
    message_id: int | str | None
    chat_id: int | str | None
    chat_username: str
    text: str
    raw: dict[str, Any]
    chat_type: str = ""


def _safe_multipart_filename(value: str) -> str:
    """Keep user-controlled filenames from injecting multipart header lines."""
    basename = str(value).replace("\\", "/").rsplit("/", 1)[-1]
    cleaned = "".join(
        "_" if char in {'\\', '"', "\r", "\n"} or ord(char) < 32 or 127 <= ord(char) <= 159 else char
        for char in basename
    ).strip().strip(".")
    return cleaned[:180] or "attachment"


def _validated_message_id(result: dict[str, Any]) -> int | str:
    value = result.get("message_id")
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise EitaaYarError("پاسخ ایتایار شناسه پیام معتبر ندارد؛ وضعیت انتشار قطعی نیست.")
    text = str(value).strip()
    if len(text) > 24 or not text.isdecimal() or int(text) <= 0:
        raise EitaaYarError("پاسخ ایتایار شناسه پیام معتبر ندارد؛ وضعیت انتشار قطعی نیست.")
    return value


class EitaaYarClient:
    """Small client for the documented EitaaYar Bot API.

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
            raise EitaaYarError("توکن ایتایار معتبر نیست؛ مقدار دریافتی از پنل ایتایار را بررسی کن.")
        return token.strip()

    @staticmethod
    def validate_chat_id(chat_id: str) -> str:
        if not isinstance(chat_id, str) or not _CHAT_RE.fullmatch(chat_id.strip()):
            raise EitaaYarError("برای جلوگیری از ارسال پیام شخصی، فقط نام کاربری عمومی کانال (بدون @) مجاز است؛ شناسه عددی پذیرفته نمی‌شود.")
        return chat_id.strip().lstrip("@")

    def _request(self, method: str, fields: dict[str, Any] | None = None) -> dict[str, Any]:
        if method not in {"getMe", "sendMessage"}:
            raise EitaaYarError("متد در این نسخه از اتصال ایتایار مجاز نیست.")
        url = f"{API_ORIGIN}/api/{self._token}/{method}"
        body = urllib.parse.urlencode({
            key: str(value) for key, value in (fields or {}).items() if value is not None
        }).encode("utf-8")
        request = urllib.request.Request(
            url, data=body if method != "getMe" else b"",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
                "User-Agent": f"VitrinAI/{__version__} EitaaYar",
            },
            method="POST",
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                if response.geturl() != url:
                    raise EitaaYarError("تغییرمسیر API ایتایار رد شد.")
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as exc:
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
        destination = self.validate_chat_id(chat_id)
        if not isinstance(text, str) or not text.strip() or len(text) > 4000:
            raise EitaaYarError("متن انتشار باید بین ۱ تا ۴۰۰۰ نویسه باشد.")
        if title is not None and (not isinstance(title, str) or len(title) > 255):
            raise EitaaYarError("عنوان انتشار معتبر نیست یا بیش از ۲۵۵ نویسه است.")
        if date is not None and (type(date) is not int or date <= 0):
            raise EitaaYarError("زمان‌بندی API باید timestamp مثبت باشد.")
        data = self._request("sendMessage", {
            "chat_id": destination,
            "text": text,
            "title": title,
            "disable_notification": 1 if disable_notification else None,
            "date": date,
        })
        result = data.get("result")
        if not isinstance(result, dict):
            raise EitaaYarError("پاسخ ارسال ایتایار شناسه پیام را برنگرداند.")
        message_id = _validated_message_id(result)
        chat = result.get("chat") if isinstance(result.get("chat"), dict) else {}
        returned_text = result.get("text")
        if returned_text is not None and returned_text != text:
            raise EitaaYarError("متن بازگشتی با متن تأییدشده یکسان نیست؛ وضعیت انتشار نیازمند بررسی دستی است.")
        send_result = EitaaYarSendResult(
            message_id=message_id,
            chat_id=chat.get("id"),
            chat_username=str(chat.get("username") or ""),
            text=str(returned_text if returned_text is not None else text),
            raw=result,
            chat_type=str(chat.get("type") or "").casefold(),
        )
        verify_eitaayar_destination(destination, send_result)
        return send_result

    def send_file(self, chat_id: str, file_path: Path, *, caption: str = "",
                   title: str | None = None, date: int | None = None,
                   expected_sha256: str | None = None,
                   filename: str | None = None) -> EitaaYarSendResult:
        destination = self.validate_chat_id(chat_id)
        path = Path(file_path).expanduser().resolve(strict=True)
        if not path.is_file() or path.stat().st_size <= 0 or path.stat().st_size > MAX_UPLOAD_BYTES:
            raise EitaaYarError("فایل پیوست خالی، نامعتبر یا بزرگ‌تر از سقف ۲۰ مگابایت است.")
        if not isinstance(caption, str) or len(caption) > 1000:
            raise EitaaYarError("توضیح پیوست باید متن و حداکثر ۱۰۰۰ نویسه باشد.")
        if title is not None and (not isinstance(title, str) or len(title) > 255):
            raise EitaaYarError("عنوان رسانه معتبر نیست یا بیش از ۲۵۵ نویسه است.")
        if date is not None and (type(date) is not int or date <= 0):
            raise EitaaYarError("زمان‌بندی API باید timestamp مثبت باشد.")
        # Bound the read itself, not only the earlier stat(), to avoid an oversized
        # replacement file causing unbounded memory use between validation and upload.
        with path.open("rb") as handle:
            content = handle.read(MAX_UPLOAD_BYTES + 1)
        if not content or len(content) > MAX_UPLOAD_BYTES:
            raise EitaaYarError("فایل پیوست خالی، نامعتبر یا بزرگ‌تر از سقف ۲۰ مگابایت است.")
        if expected_sha256 is not None:
            if not isinstance(expected_sha256, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256):
                raise EitaaYarError("هش تأییدشده رسانه معتبر نیست؛ ارسال مسدود شد.")
            actual_sha256 = hashlib.sha256(content).hexdigest()
            if actual_sha256.lower() != expected_sha256.lower():
                raise EitaaYarError("محتوای فایل رسانه با هش نسخه تأییدشده یکسان نیست؛ ارسال مسدود شد.")
        boundary = "----VitrinAI" + uuid.uuid4().hex
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        parts = []
        for name, value in (("chat_id", destination), ("caption", caption),
                            ("title", title or ""),
                            ("date", str(date) if date is not None else "")):
            if value:
                parts.extend([
                    f"--{boundary}\r\n".encode(),
                    f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
                    value.encode("utf-8") + b"\r\n",
                ])
        safe_filename = _safe_multipart_filename(filename if filename is not None else path.name)
        parts.extend([
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="file"; filename="{safe_filename}"\r\n'.encode(),
            f"Content-Type: {mime}\r\n\r\n".encode(),
            content + b"\r\n",
            f"--{boundary}--\r\n".encode(),
        ])
        body = b"".join(parts)
        url = f"{API_ORIGIN}/api/{self._token}/sendDocument"
        request = urllib.request.Request(
            url, data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                     "Accept": "application/json", "User-Agent": f"VitrinAI/{__version__} EitaaYar"},
            method="POST",
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                if response.geturl() != url:
                    raise EitaaYarError("تغییرمسیر API ایتایار رد شد.")
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as exc:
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
            raise EitaaYarError("ایتایار ارسال فایل را تأیید نکرد.")
        result = data["result"]
        message_id = _validated_message_id(result)
        chat = result.get("chat") if isinstance(result.get("chat"), dict) else {}
        returned_caption = result.get("caption")
        if returned_caption is not None and returned_caption != caption:
            raise EitaaYarError("زیرنویس بازگشتی با متن تأییدشده یکسان نیست؛ وضعیت ارسال نیازمند بررسی دستی است.")
        send_result = EitaaYarSendResult(
            message_id=message_id, chat_id=chat.get("id"),
            chat_username=str(chat.get("username") or ""),
            text=str(returned_caption if returned_caption is not None else caption), raw=result,
            chat_type=str(chat.get("type") or "").casefold(),
        )
        verify_eitaayar_destination(destination, send_result)
        return send_result


def verify_eitaayar_destination(chat_id: str, result: EitaaYarSendResult) -> None:
    """Require a public-channel response and the exact approved public username."""
    expected = EitaaYarClient.validate_chat_id(chat_id)
    if result.chat_type != "public":
        raise EitaaYarError(
            "پاسخ ایتایار عمومی‌بودن مقصد کانال را تأیید نکرد؛ نتیجه مبهم است و ارسال تکرار نمی‌شود."
        )
    if result.chat_username.lstrip("@").casefold() != expected.casefold():
        raise EitaaYarError(
            "API پاسخ ارسال داد اما نام کاربری مقصد با مقصد تأییدشده تطبیق ندارد؛ ارسال تکرار نشود."
        )


def validate_eitaayar_channel_target(configured_username: str, profile_username: str) -> str:
    """Require the publishing destination to match the configured public channel profile."""
    if not str(profile_username or "").strip():
        raise EitaaYarError(
            "ابتدا نام کاربری عمومی کانال را در مشخصات کانال ثبت کن؛ انتشار بدون پروفایل کانال مجاز نیست."
        )
    configured = EitaaYarClient.validate_chat_id(configured_username)
    expected = EitaaYarClient.validate_chat_id(profile_username)
    if configured.casefold() != expected.casefold():
        raise EitaaYarError(
            "مقصد انتشار باید دقیقاً با نام کاربری عمومی ثبت‌شده در مشخصات کانال یکسان باشد."
        )
    return configured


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
