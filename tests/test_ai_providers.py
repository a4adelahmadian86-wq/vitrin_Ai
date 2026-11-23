from vitrin_ai.browser import AI_WEB_PROVIDERS, DEFAULT_AI_PROVIDER, probe_ai_provider


class FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_chatgpt_web_is_the_only_quality_first_free_provider():
    assert DEFAULT_AI_PROVIDER == "chatgpt"
    assert list(AI_WEB_PROVIDERS) == ["chatgpt"]
    assert AI_WEB_PROVIDERS["chatgpt"]["url"] == "https://chatgpt.com/"


def test_probe_reports_reachable_page(monkeypatch):
    import vitrin_ai.browser as browser

    monkeypatch.setattr(browser.urllib.request, "urlopen", lambda *args, **kwargs: FakeResponse())
    ok, detail = probe_ai_provider("chatgpt")
    assert ok
    assert "200" in detail


def test_probe_reports_unreachable_page(monkeypatch):
    import urllib.error
    import vitrin_ai.browser as browser

    def fail(*args, **kwargs):
        raise urllib.error.URLError("blocked")
    monkeypatch.setattr(browser.urllib.request, "urlopen", fail)
    ok, detail = probe_ai_provider("chatgpt")
    assert not ok
    assert "دسترسی برقرار نشد" in detail


def test_probe_rejects_unknown_provider():
    ok, detail = probe_ai_provider("not-a-provider")
    assert not ok
    assert "ناشناخته" in detail
