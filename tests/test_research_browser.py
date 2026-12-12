from vitrin_ai.eitaa import MarionetteClient
import pytest


def test_marionette_public_research_navigation_is_disabled_without_browser_requests():
    client = MarionetteClient()
    calls = []
    client.command = lambda name, params=None: calls.append((name, params))
    with pytest.raises(ValueError, match="HTTPS محدودشده"):
        client.navigate_public_research(
            "https://html.duckduckgo.com/html/?q=public+market+research"
        )
    assert calls == []


def test_marionette_public_research_rejects_other_hosts_and_paths():
    client = MarionetteClient()
    calls = []
    client.command = lambda name, params=None: calls.append((name, params))
    for url in (
        "https://web.eitaa.com/",
        "https://example.com/",
        "http://html.duckduckgo.com/html/?q=test",
        "https://html.duckduckgo.com.evil.example/html/?q=test",
        "https://html.duckduckgo.com/redirect?q=test",
    ):
        with pytest.raises(ValueError):
            client.navigate_public_research(url)
    assert calls == []
