import json
from io import BytesIO
from unittest.mock import patch

import pytest

from vitrin_ai.ai_provider import AIProviderError, GroqFreeTierClient, API_URL


class FakeSecrets:
    def __init__(self, value="test-secret"):
        self.value = value

    def get(self, name):
        assert name == "groq_api_key"
        return self.value


def test_groq_client_is_disabled_until_owner_accepts_all_conditions():
    client = GroqFreeTierClient(FakeSecrets())
    assert not client.configured()
    with pytest.raises(AIProviderError, match="تأیید صریح مالک"):
        client.complete([{"role": "user", "content": "سلام"}])
    accepted_without_key = GroqFreeTierClient(
        FakeSecrets(None), owner_authorized=True, free_tier_confirmed=True,
        zero_data_retention_confirmed=True, us_processing_accepted=True,
    )
    assert not accepted_without_key.configured()
    with pytest.raises(AIProviderError, match="کلید API"):
        accepted_without_key.complete([{"role": "user", "content": "سلام"}])
    accepted = GroqFreeTierClient(
        FakeSecrets(), owner_authorized=True, free_tier_confirmed=True,
        zero_data_retention_confirmed=True, us_processing_accepted=True,
    )
    assert accepted.configured()


def test_groq_client_sends_openai_compatible_request_and_parses_response():
    body = json.dumps({
        "id": "req-test",
        "model": "openai/gpt-oss-120b",
        "choices": [{"message": {"content": "پاسخ آزمایشی"}}],
        "usage": {"total_tokens": 12},
    }).encode()
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self): return body
    with patch("vitrin_ai.ai_provider.urllib.request.urlopen", return_value=Response()) as mocked:
        client = GroqFreeTierClient(FakeSecrets(), owner_authorized=True, free_tier_confirmed=True, zero_data_retention_confirmed=True, us_processing_accepted=True)
        result = client.complete([{"role": "user", "content": "سلام"}])
    req = mocked.call_args.args[0]
    assert req.full_url == API_URL
    assert req.get_header("Authorization") == "Bearer test-secret"
    sent = json.loads(req.data)
    assert sent["model"] == "openai/gpt-oss-120b"
    assert sent["stream"] is False
    assert result["text"] == "پاسخ آزمایشی"
    assert result["usage"]["total_tokens"] == 12


def test_groq_client_rejects_unapproved_model_and_invalid_messages():
    with pytest.raises(ValueError):
        GroqFreeTierClient(FakeSecrets(), model="some-paid-model", owner_authorized=True, free_tier_confirmed=True, zero_data_retention_confirmed=True, us_processing_accepted=True)
    client = GroqFreeTierClient(FakeSecrets(), owner_authorized=True, free_tier_confirmed=True, zero_data_retention_confirmed=True, us_processing_accepted=True)
    with pytest.raises(ValueError):
        client.complete([{"role": "tool", "content": "unexpected"}])


def test_groq_rate_limit_fails_closed_without_paid_fallback():
    import urllib.error
    error = urllib.error.HTTPError(API_URL, 429, "rate limited", {}, BytesIO(b""))
    with patch("vitrin_ai.ai_provider.urllib.request.urlopen", side_effect=error):
        with pytest.raises(AIProviderError, match="هیچ مسیر پولی"):
            GroqFreeTierClient(FakeSecrets(), owner_authorized=True, free_tier_confirmed=True, zero_data_retention_confirmed=True, us_processing_accepted=True).complete([{"role": "user", "content": "test"}])


@pytest.mark.skipif(__import__("os").name != "nt", reason="Windows DPAPI is only available on Windows")
def test_windows_secret_store_roundtrip(tmp_path):
    from vitrin_ai.secret_store import WindowsSecretStore
    store = WindowsSecretStore(tmp_path)
    store.set("test_key", "secret-value")
    assert store.get("test_key") == "secret-value"
    store.delete("test_key")
    assert store.get("test_key") is None
