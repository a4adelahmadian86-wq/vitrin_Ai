from vitrin_ai.eitaa import MarionetteClient


def test_marionette_public_research_navigation_is_allowlisted():
    client = MarionetteClient()
    calls = []
    client.command = lambda name, params=None: calls.append((name, params))
    client.execute_script = lambda script: "https://html.duckduckgo.com/html/?q=public+market+research"
    client.navigate_public_research(
        "https://html.duckduckgo.com/html/?q=public+market+research"
    )
    assert calls == [(
        "WebDriver:Navigate",
        {"url": "https://html.duckduckgo.com/html/?q=public+market+research"},
    )]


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
        try:
            client.navigate_public_research(url)
        except ValueError:
            pass
        else:
            raise AssertionError(f"URL should have been rejected: {url}")
    assert calls == []
