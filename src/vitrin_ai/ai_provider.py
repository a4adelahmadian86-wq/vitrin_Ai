from __future__ import annotations

import ctypes
import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import __version__


GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
PRIMARY_MODEL = "openai/gpt-oss-120b"
FAST_MODEL = "openai/gpt-oss-20b"
EVALUATION_ONLY_MODELS = ("qwen/qwen3.8-27b",)
MODEL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{2,99}$")
SUGGESTED_MODELS = (PRIMARY_MODEL, FAST_MODEL)
MAX_PROMPT_CHARS = 60_000
MAX_OUTPUT_TOKENS = 8_000


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# Until Persian task benchmarks exist, quality-sensitive tasks stay on the
# production GPT-OSS 120B model. Qwen is preview-only and cannot be routed here.
TASK_MODEL_ROUTING = {
    "research": PRIMARY_MODEL,
    "strategy": PRIMARY_MODEL,
    "project": PRIMARY_MODEL,
    "writing": PRIMARY_MODEL,
    "customer_support": PRIMARY_MODEL,
    "quality_review": PRIMARY_MODEL,
    "classification": PRIMARY_MODEL,
}


class AIProviderError(RuntimeError):
    """Safe, user-readable provider/configuration failure."""


@dataclass(frozen=True)
class AIConsent:
    provider_authorized: bool
    free_tier_confirmed: bool
    zdr_confirmed: bool
    us_processing_accepted: bool

    @property
    def complete(self) -> bool:
        return all((
            self.provider_authorized,
            self.free_tier_confirmed,
            self.zdr_confirmed,
            self.us_processing_accepted,
        ))


class WindowsDPAPISecretStore:
    """Encrypts the API key for the current Windows user using DPAPI."""

    def __init__(self, path: Path):
        self.path = Path(path)

    @staticmethod
    def _crypt(data: bytes, *, decrypt: bool) -> bytes:
        if os.name != "nt":
            raise AIProviderError("ذخیره امن کلید فقط روی Windows با DPAPI فعال است.")
        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

        def blob(value: bytes):
            buffer = (ctypes.c_ubyte * len(value)).from_buffer_copy(value)
            return DATA_BLOB(len(value), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte))), buffer

        source, source_buffer = blob(data)
        destination = DATA_BLOB()
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32
        crypt32.CryptProtectData.argtypes = [
            ctypes.POINTER(DATA_BLOB), ctypes.c_wchar_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(DATA_BLOB),
        ]
        crypt32.CryptProtectData.restype = ctypes.c_int
        crypt32.CryptUnprotectData.argtypes = [
            ctypes.POINTER(DATA_BLOB), ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(DATA_BLOB),
        ]
        crypt32.CryptUnprotectData.restype = ctypes.c_int
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        if decrypt:
            ok = crypt32.CryptUnprotectData(
                ctypes.byref(source), None, None, None, None, 0x1, ctypes.byref(destination)
            )
        else:
            ok = crypt32.CryptProtectData(
                ctypes.byref(source), "Vitrin AI Groq API key", None, None, None, 0x1,
                ctypes.byref(destination)
            )
        if not ok:
            raise AIProviderError("رمزگذاری/بازیابی امن کلید با Windows DPAPI ناموفق بود.")
        try:
            return ctypes.string_at(destination.pbData, destination.cbData)
        finally:
            kernel32.LocalFree(destination.pbData)

    def save(self, secret: str) -> None:
        value = secret.strip()
        if not value.startswith("gsk_") or not 20 <= len(value) <= 300:
            raise AIProviderError("کلید Groq معتبر به نظر نمی‌رسد؛ کلید باید با gsk_ شروع شود.")
        encrypted = self._crypt(value.encode("utf-8"), decrypt=False)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_bytes(encrypted)
        os.replace(temporary, self.path)

    def load(self) -> str:
        if not self.path.is_file():
            raise AIProviderError("کلید API هنوز در این رایانه ذخیره نشده است.")
        try:
            return self._crypt(self.path.read_bytes(), decrypt=True).decode("utf-8")
        except (OSError, UnicodeError) as exc:
            raise AIProviderError("کلید ذخیره‌شده قابل بازیابی نیست؛ آن را دوباره ثبت کن.") from exc

    def delete(self) -> None:
        self.path.unlink(missing_ok=True)


class GroqAIProvider:
    """Free-tier-only, fixed-endpoint Groq client with privacy gates.

    It never configures billing, retries a request through another model/provider,
    uses browser sessions, or logs prompts/responses. Customer-private and
    confidential inputs are rejected even when the provider consent is enabled.
    """

    def __init__(self, store, secret_store: WindowsDPAPISecretStore, timeout: float = 90.0):
        self.store = store
        self.secret_store = secret_store
        self.timeout = timeout

    def consent(self) -> AIConsent:
        get = self.store.get_setting
        return AIConsent(
            provider_authorized=get("groq_provider_authorized") == "1",
            free_tier_confirmed=get("groq_free_tier_confirmed") == "1",
            zdr_confirmed=get("groq_zdr_confirmed") == "1",
            us_processing_accepted=get("groq_us_processing_accepted") == "1",
        )

    def set_consent(self, consent: AIConsent) -> None:
        values = {
            "groq_provider_authorized": consent.provider_authorized,
            "groq_free_tier_confirmed": consent.free_tier_confirmed,
            "groq_zdr_confirmed": consent.zdr_confirmed,
            "groq_us_processing_accepted": consent.us_processing_accepted,
        }
        for key, value in values.items():
            self.store.set_setting(key, "1" if value else "0")

    def selected_model(self) -> str:
        model = self.store.get_setting("groq_model", PRIMARY_MODEL).strip()
        if model not in SUGGESTED_MODELS:
            return PRIMARY_MODEL
        return model

    def set_model(self, model: str) -> None:
        if not isinstance(model, str) or not MODEL_ID_RE.fullmatch(model.strip()):
            raise AIProviderError("شناسه مدل معتبر نیست.")
        if model.strip() not in SUGGESTED_MODELS:
            raise AIProviderError(
                "برای تولید فقط GPT-OSS 120B یا GPT-OSS 20B مجاز است؛ Qwen 3.8 فعلاً فقط برای آزمون ارزیابی است."
            )
        self.store.set_setting("groq_model", model.strip())

    def save_api_key(self, key: str) -> None:
        self.secret_store.save(key)

    def clear_api_key(self) -> None:
        self.secret_store.delete()

    def is_ready(self) -> bool:
        return self.consent().complete and self.secret_store.path.is_file()

    def complete(self, *, task_type: str, prompt: str, data_class: str = "public",
                 max_tokens: int = 4000, evaluation_model: str | None = None) -> dict[str, Any]:
        if not self.consent().complete:
            raise AIProviderError(
                "اتصال هوش مصنوعی قفل است؛ تأیید سرویس، طرح رایگان، فعال‌بودن ZDR "
                "و پذیرش پردازش در آمریکا باید کامل باشد."
            )
        if data_class not in {"public", "anonymized"}:
            raise AIProviderError(
                "برای حفاظت از حریم خصوصی، ارسال داده خصوصی مشتری یا اطلاعات محرمانه به مدل ابری مسدود است."
            )
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT_CHARS:
            raise AIProviderError("متن درخواست خالی است یا از سقف امن این نسخه بیشتر است.")
        if task_type not in TASK_MODEL_ROUTING:
            raise AIProviderError("نوع وظیفه در مسیریاب هوش مصنوعی تعریف نشده است.")
        model = self.selected_model()
        if evaluation_model is not None:
            allowed_evaluation_models = {PRIMARY_MODEL, FAST_MODEL, *EVALUATION_ONLY_MODELS}
            if evaluation_model not in allowed_evaluation_models:
                raise AIProviderError("مدل فقط برای ارزیابی مجاز نیست.")
            model = evaluation_model
        if not 1 <= int(max_tokens) <= MAX_OUTPUT_TOKENS:
            raise AIProviderError("حد خروجی درخواستی خارج از محدوده مجاز است.")
        api_key = self.secret_store.load()
        payload = {
            "model": model,
            # Groq's reasoning-model guidance recommends placing instructions in
            # the user message rather than using a system role.
            "messages": [{
                "role": "user",
                "content": (
                    "پاسخ را دقیق، مستند و به زبان فارسی معیار ارائه کن. "
                    "اگر داده کافی نیست، صریحاً اعلام کن و چیزی جعل نکن.\n\n"
                    + prompt
                ),
            }],
            "temperature": 0.6 if task_type == "writing" else 0.2,
            "max_completion_tokens": int(max_tokens),
        }
        # Groq documents different controls: GPT-OSS rejects reasoning_format;
        # Qwen 3.8 supports reasoning_format=hidden.
        if model in {PRIMARY_MODEL, FAST_MODEL}:
            payload["include_reasoning"] = False
        else:
            payload["reasoning_format"] = "hidden"
        request = urllib.request.Request(
            GROQ_ENDPOINT,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": f"VitrinAI/{__version__} privacy-gated",
            },
            method="POST",
        )
        try:
            opener = urllib.request.build_opener(_NoRedirectHandler)
            with opener.open(request, timeout=self.timeout) as response:
                raw = response.read(2_000_001)
                if len(raw) > 2_000_000:
                    raise AIProviderError("پاسخ سرویس از سقف امن اندازه بیشتر است.")
                data = json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            # Do not echo provider response bodies: they may contain request metadata.
            if exc.code == 429:
                raise AIProviderError("سهمیه رایگان یا محدودیت نرخ Groq پر شده است؛ هیچ مسیر پولی جایگزین نمی‌شود.") from None
            if exc.code in {401, 403}:
                raise AIProviderError("کلید یا مجوز حساب Groq معتبر نیست؛ هیچ داده‌ای دوباره ارسال نشد.") from None
            if exc.code >= 500:
                raise AIProviderError(f"سرویس Groq موقتاً خطا داد (HTTP {exc.code})؛ بعداً دوباره تلاش کن.") from None
            raise AIProviderError(f"درخواست Groq پذیرفته نشد (HTTP {exc.code}).") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise AIProviderError("اتصال به Groq برقرار نشد؛ درخواست به سرویس دیگری منتقل نشده است.") from None
        except (UnicodeError, json.JSONDecodeError):
            raise AIProviderError("پاسخ سرویس قابل‌خواندن نبود.") from None

        try:
            answer = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise AIProviderError("پاسخ سرویس ساختار مورد انتظار را نداشت.") from None
        if not isinstance(answer, str) or not answer.strip():
            raise AIProviderError("مدل پاسخ متنی معتبری برنگرداند.")
        usage = data.get("usage") or {}
        return {
            "model": model,
            "content": answer.strip(),
            "usage": {
                "prompt_tokens": int(usage.get("prompt_tokens", 0) or 0),
                "completion_tokens": int(usage.get("completion_tokens", 0) or 0),
                "total_tokens": int(usage.get("total_tokens", 0) or 0),
            },
        }

    def evaluate(self, *, model: str, prompt: str) -> dict[str, Any]:
        """Run a synthetic, non-personal quality case on an explicit allowlisted model."""
        return self.complete(
            task_type="quality_review", data_class="public", max_tokens=1200,
            prompt=prompt, evaluation_model=model,
        )

    def test_connection(self) -> dict[str, Any]:
        """Send a synthetic, non-personal probe only after all privacy gates pass."""
        return self.complete(
            task_type="quality_review",
            data_class="public",
            max_tokens=120,
            prompt="فقط این جمله را به فارسی روان بازنویسی کن: «سامانه باید خطا را روشن و بدون پنهان‌کاری گزارش کند.»",
        )
