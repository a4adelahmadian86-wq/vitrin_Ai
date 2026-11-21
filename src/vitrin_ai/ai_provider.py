from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Protocol


API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-oss-120b"
ALLOWED_MODELS = {
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
}


class SecretReader(Protocol):
    def get(self, name: str) -> str | None: ...


class AIProviderError(RuntimeError):
    pass


class GroqFreeTierClient:
    """Disabled-by-default OpenAI-compatible client.

    This code never signs up, upgrades an account, configures billing, or falls
    back to a paid provider. The account's actual tier is controlled by its owner.
    """

    provider_name = "Groq Free Tier (candidate)"

    def __init__(self, secrets: SecretReader, model: str = DEFAULT_MODEL, *,
                 owner_authorized: bool = False,
                 free_tier_confirmed: bool = False,
                 zero_data_retention_confirmed: bool = False,
                 us_processing_accepted: bool = False):
        if model not in ALLOWED_MODELS:
            raise ValueError("مدل انتخابی در فهرست محدود و مجاز ویترین نیست.")
        self.secrets = secrets
        self.model = model
        self.owner_authorized = owner_authorized
        self.free_tier_confirmed = free_tier_confirmed
        self.zero_data_retention_confirmed = zero_data_retention_confirmed
        self.us_processing_accepted = us_processing_accepted

    def configured(self) -> bool:
        return bool(
            self.secrets.get("groq_api_key")
            and self.owner_authorized
            and self.free_tier_confirmed
            and self.zero_data_retention_confirmed
            and self.us_processing_accepted
        )

    def complete(self, messages: list[dict[str, str]], *,
                 max_tokens: int = 2048, temperature: float = 0.2) -> dict[str, Any]:
        if not self.owner_authorized:
            raise AIProviderError("استفاده از ارائه‌دهنده هنوز به تأیید صریح مالک نرسیده است.")
        if not self.free_tier_confirmed:
            raise AIProviderError("حساب رایگان تأیید نشده؛ درخواست متوقف شد تا هزینه ناخواسته ایجاد نشود.")
        if not self.zero_data_retention_confirmed:
            raise AIProviderError("فعال‌بودن Zero Data Retention تأیید نشده است.")
        if not self.us_processing_accepted:
            raise AIProviderError("پردازش داده در مراکز داده آمریکا تأیید نشده است.")
        key = self.secrets.get("groq_api_key")
        if not key:
            raise AIProviderError("کلید API در مخزن امن محلی ثبت نشده است.")
        if not messages or any(
            not isinstance(m, dict) or m.get("role") not in {"system", "user", "assistant"}
            or not isinstance(m.get("content"), str)
            for m in messages
        ):
            raise ValueError("ساختار پیام‌های ورودی معتبر نیست.")
        if not 1 <= max_tokens <= 8192:
            raise ValueError("حداکثر طول پاسخ خارج از محدوده مجاز است.")
        payload = json.dumps({
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }).encode("utf-8")
        request = urllib.request.Request(
            API_URL, data=payload, method="POST",
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                raise AIProviderError("سهمیه یا محدودیت سرعت ارائه‌دهنده پر شده است؛ هیچ مسیر پولی فعال نمی‌شود.") from None
            if exc.code in {401, 403}:
                raise AIProviderError("کلید یا مجوز حساب ارائه‌دهنده معتبر نیست.") from None
            raise AIProviderError(f"ارائه‌دهنده خطای HTTP {exc.code} برگرداند.") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise AIProviderError("ارتباط با ارائه‌دهنده برقرار نشد؛ کار در صف محلی باقی می‌ماند.") from None
        except (UnicodeError, json.JSONDecodeError):
            raise AIProviderError("پاسخ ارائه‌دهنده قابل خواندن نبود.") from None
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise AIProviderError("ساختار پاسخ ارائه‌دهنده غیرمنتظره است.") from None
        if not isinstance(text, str):
            raise AIProviderError("متن پاسخ ارائه‌دهنده معتبر نیست.")
        return {
            "text": text,
            "model": data.get("model", self.model),
            "usage": data.get("usage", {}),
            "request_id": data.get("id", ""),
        }
