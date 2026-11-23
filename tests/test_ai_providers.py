from vitrin_ai.browser import AI_WEB_PROVIDERS, DEFAULT_AI_PROVIDER, probe_ai_provider


class FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_default_provider_is_domestic_free_chat():
    assert DEFAULT_AI_PROVIDER == "1xai"
    assert "afarinai" in AI_WEB_PROVIDERS
    assert "1xai" in AI_WEB_PROVIDERS
    assert "globot" not in AI_WEB_PROVIDERS
    assert "ChatGPT" not in AI_WEB_PROVIDERS


def test_probe_reports_reachable_page(monkeypatch):
    import vitrin_ai.browser as browser

    monkeypatch.setattr(browser.urllib.request, "urlopen", lambda *args, **kwargs: FakeResponse())
    ok, detail = probe_ai_provider("1xai")
    assert ok
    assert "200" in detail


def test_probe_reports_unreachable_page(monkeypatch):
    import urllib.error
    import vitrin_ai.browser as browser

    def fail(*args, **kwargs):
        raise urllib.error.URLError("blocked")
    monkeypatch.setattr(browser.urllib.request, "urlopen", fail)
    ok, detail = probe_ai_provider("afarinai")
    assert not ok
    assert "دسترسی برقرار نشد" in detail


def test_probe_rejects_unknown_provider():
    ok, detail = probe_ai_provider("not-a-provider")
    assert not ok
    assert "ناشناخته" in detail
