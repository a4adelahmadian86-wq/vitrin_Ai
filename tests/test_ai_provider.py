import json
import urllib.error
from pathlib import Path

import pytest

from vitrin_ai.ai_provider import (
    AIConsent,
    AIProviderError,
    GroqAIProvider,
    PRIMARY_MODEL,
    FAST_MODEL,
    PRODUCTION_MODELS,
    TASK_MODEL_ROUTING,
)


class FakeStore:
    def __init__(self):
        self.values = {}

    def get_setting(self, key, default=""):
        return self.values.get(key, default)

    def set_setting(self, key, value):
        self.values[key] = value


class FakeSecretStore:
    def __init__(self, path, key="gsk_test_key_123456789012345"):
        self.path = Path(path)
        self.key = key
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(b"encrypted-placeholder")

    def load(self):
        return self.key

    def save(self, value):
        self.key = value
        self.path.write_bytes(b"encrypted-placeholder")

    def delete(self):
        self.path.unlink(missing_ok=True)


def configured_provider(tmp_path):
    store = FakeStore()
    provider = GroqAIProvider(store, FakeSecretStore(tmp_path / "key.dpapi"))
    provider.set_consent(AIConsent(True, True, True, True))
    return store, provider


def test_provider_locked_until_all_four_privacy_consents(tmp_path):
    store = FakeStore()
    provider = GroqAIProvider(store, FakeSecretStore(tmp_path / "key.dpapi"))
    provider.set_consent(AIConsent(True, True, False, True))
    with pytest.raises(AIProviderError, match="ZDR"):
        provider.complete(task_type="research", prompt="آزمون")
    assert not provider.is_ready()


@pytest.mark.parametrize("data_class", ["private", "confidential", "customer_private"])
def test_private_or_confidential_data_is_always_rejected(tmp_path, data_class):
    _, provider = configured_provider(tmp_path)
    with pytest.raises(AIProviderError, match="حریم خصوصی"):
        provider.complete(task_type="customer_support", prompt="محتوای محرمانه", data_class=data_class)


def test_all_sensitive_tasks_are_routed_to_production_model_until_benchmark():
    assert set(TASK_MODEL_ROUTING.values()) == {PRIMARY_MODEL}


def test_unknown_task_type_is_rejected_without_network(tmp_path):
    _, provider = configured_provider(tmp_path)
    with pytest.raises(AIProviderError, match="نوع وظیفه"):
        provider.complete(task_type="unknown", prompt="test")


def test_successful_request_uses_fixed_endpoint_and_primary_model(monkeypatch, tmp_path):
    _, provider = configured_provider(tmp_path)
    seen = {}

    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self, size):
            return json.dumps({
                "choices": [{"message": {"content": "پاسخ فارسی"}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20},
            }).encode()

    def fake_urlopen(request, timeout):
        seen["url"] = request.full_url
        seen["body"] = json.loads(request.data.decode())
        seen["authorization"] = request.get_header("Authorization")
        seen["timeout"] = timeout
        return Response()

    class FakeOpener:
        def open(self, request, timeout):
            return fake_urlopen(request, timeout)

    monkeypatch.setattr("urllib.request.build_opener", lambda *args: FakeOpener())
    result = provider.complete(task_type="research", prompt="فقط داده عمومی", data_class="public")
    assert seen["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert seen["body"]["model"] == PRIMARY_MODEL
    assert seen["authorization"].startswith("Bearer gsk_")
    assert result["content"] == "پاسخ فارسی"
    assert result["usage"]["total_tokens"] == 20


def test_rate_limit_fails_closed_without_retry_or_fallback(monkeypatch, tmp_path):
    _, provider = configured_provider(tmp_path)
    calls = []

    def fake_urlopen(*args, **kwargs):
        calls.append(1)
        raise urllib.error.HTTPError(
            "https://api.groq.com/openai/v1/chat/completions", 429, "limited", {}, None
        )

    class FakeOpener:
        def open(self, request, timeout):
            return fake_urlopen(request, timeout)

    monkeypatch.setattr("urllib.request.build_opener", lambda *args: FakeOpener())
    with pytest.raises(AIProviderError, match="هیچ مسیر پولی"):
        provider.complete(task_type="writing", prompt="متن عمومی")
    assert len(calls) == 1


def test_provider_does_not_echo_http_error_body(monkeypatch, tmp_path):
    _, provider = configured_provider(tmp_path)

    def fake_urlopen(*args, **kwargs):
        raise urllib.error.HTTPError(
            "https://api.groq.com/openai/v1/chat/completions", 401, "unauthorized", {},
            __import__("io").BytesIO(b"secret request content"),
        )

    class FakeOpener:
        def open(self, request, timeout):
            return fake_urlopen(request, timeout)

    monkeypatch.setattr("urllib.request.build_opener", lambda *args: FakeOpener())
    with pytest.raises(AIProviderError) as exc:
        provider.complete(task_type="research", prompt="public")
    assert "secret request content" not in str(exc.value)


def test_invalid_prompt_and_size_fail_before_network(tmp_path):
    _, provider = configured_provider(tmp_path)
    with pytest.raises(AIProviderError, match="خالی"):
        provider.complete(task_type="research", prompt=" ")
    with pytest.raises(AIProviderError, match="سقف امن"):
        provider.complete(task_type="research", prompt="x" * 60_001)


def test_consent_changes_are_persisted_without_storing_secrets_in_settings(tmp_path):
    store, provider = configured_provider(tmp_path)
    provider.save_api_key("gsk_another_valid_test_key_123456789")
    assert provider.is_ready()
    assert all("gsk_" not in value for value in store.values.values())


def test_windows_dpapi_secret_roundtrip(tmp_path):
    import os
    from vitrin_ai.ai_provider import WindowsDPAPISecretStore

    if os.name != "nt":
        pytest.skip("Windows DPAPI is available only on Windows")
    secret = WindowsDPAPISecretStore(tmp_path / "secret.dpapi")
    original = "gsk_windows_dpapi_roundtrip_test_123456789"
    secret.save(original)
    assert secret.path.read_bytes() != original.encode("utf-8")
    assert secret.load() == original
    secret.delete()
    assert not secret.path.exists()


def test_selected_model_is_saved_and_used_by_default(tmp_path, monkeypatch):
    store, provider = configured_provider(tmp_path)
    provider.set_model(FAST_MODEL)
    assert provider.selected_model() == FAST_MODEL
    seen = {}

    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, size):
            return json.dumps({"choices": [{"message": {"content": "پاسخ"}}]}).encode()

    class FakeOpener:
        def open(self, request, timeout):
            seen["model"] = json.loads(request.data.decode())["model"]
            return Response()

    monkeypatch.setattr("urllib.request.build_opener", lambda *args: FakeOpener())
    provider.complete(task_type="writing", prompt="متن عمومی")
    assert seen["model"] == FAST_MODEL


def test_invalid_model_id_is_rejected(tmp_path):
    _, provider = configured_provider(tmp_path)
    with pytest.raises(AIProviderError, match="شناسه مدل"):
        provider.set_model("not a model")


@pytest.mark.parametrize(
    "model",
    [
        "qwen/qwen3.8-27b",
        "vendor/unknown-model",
        "meta-llama/llama-4-scout",
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
    ],
)
def test_unreviewed_or_preview_model_cannot_be_selected_for_production(tmp_path, model):
    _, provider = configured_provider(tmp_path)
    with pytest.raises(AIProviderError, match="فهرست مجاز"):
        provider.set_model(model)


def test_tampered_legacy_model_setting_fails_closed_to_primary(tmp_path):
    store, provider = configured_provider(tmp_path)
    store.values["groq_model"] = "vendor/unknown-model"
    assert provider.selected_model() == PRIMARY_MODEL


def test_preview_model_is_available_only_for_explicit_evaluation(tmp_path):
    _, provider = configured_provider(tmp_path)
    from vitrin_ai.ai_provider import EVALUATION_ONLY_MODELS
    assert "qwen/qwen3.8-27b" in EVALUATION_ONLY_MODELS
    with pytest.raises(AIProviderError, match="فهرست مجاز"):
        provider.set_model("qwen/qwen3.8-27b")


def test_production_allowlist_contains_only_current_gpt_oss_models():
    assert set(PRODUCTION_MODELS) == {PRIMARY_MODEL, FAST_MODEL}


@pytest.mark.parametrize(
    "retired_model",
    ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"],
)
def test_retired_llama_setting_fails_closed_to_primary(tmp_path, retired_model):
    store, provider = configured_provider(tmp_path)
    store.values["groq_model"] = retired_model
    assert provider.selected_model() == PRIMARY_MODEL
