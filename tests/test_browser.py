from pathlib import Path

from vitrin_ai.browser import registered_profile_path


def test_registered_profile_path_resolves_relative_firefox_path(tmp_path: Path):
    ini = tmp_path / "profiles.ini"
    ini.write_text(
        "[Profile0]\nName=Vitrin-AI\nIsRelative=1\nPath=Profiles/vitrin.default\n",
        encoding="utf-8",
    )
    assert registered_profile_path("Vitrin-AI", ini) == (
        tmp_path / "Profiles" / "vitrin.default"
    ).resolve()


def test_registered_profile_path_resolves_absolute_path(tmp_path: Path):
    profile = tmp_path / "dedicated-profile"
    ini = tmp_path / "profiles.ini"
    ini.write_text(
        f"[Profile2]\nName=Vitrin-AI\nIsRelative=0\nPath={profile}\n",
        encoding="utf-8",
    )
    assert registered_profile_path("Vitrin-AI", ini) == profile.resolve()


def test_unregistered_profile_returns_none(tmp_path: Path):
    ini = tmp_path / "profiles.ini"
    ini.write_text("[Profile0]\nName=default\nIsRelative=1\nPath=Profiles/default\n")
    assert registered_profile_path("Vitrin-AI", ini) is None



def test_ensure_profile_creates_only_dedicated_vitrin_profile(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from vitrin_ai import browser as browser_module
    from vitrin_ai.browser import FirefoxProfile

    ini = tmp_path / "profiles.ini"
    ini.write_text(
        "[Profile0]\nName=default-release\nIsRelative=1\nPath=Profiles/personal.default\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(browser_module, "firefox_profiles_ini", lambda: ini)
    monkeypatch.setattr(browser_module, "firefox_executable", lambda: tmp_path / "firefox.exe")

    def fake_run(args, **kwargs):
        assert args[1] == "-no-remote"
        assert args[2] == "-CreateProfile"
        name, raw_path = args[3].split(" ", 1)
        assert name == "Vitrin-AI"
        dedicated = Path(raw_path)
        dedicated.mkdir(parents=True, exist_ok=True)
        ini.write_text(
            "[Profile0]\nName=default-release\nIsRelative=1\nPath=Profiles/personal.default\n"
            "[Profile1]\nName=Vitrin-AI\nIsRelative=0\nPath=" + str(dedicated) + "\n",
            encoding="utf-8",
        )
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(browser_module.subprocess, "run", fake_run)
    profile = FirefoxProfile()
    assert profile.ensure_profile()
    assert profile.profile_name == "Vitrin-AI"
    assert profile.profile_dir == (tmp_path / "Profiles" / "vitrin-ai").resolve()
    assert any(p.name == "default-release" for p in profile.refresh_profiles())


def test_open_rejects_non_http_url(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai.browser import FirefoxProfile

    monkeypatch.setattr(browser_module, "firefox_executable", lambda: tmp_path / "firefox.exe")
    profile = FirefoxProfile()
    assert not profile.open("javascript:alert(1)")
    assert "نشانی" in profile.last_error


def test_open_eitaa_automation_uses_only_dedicated_profile(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai.browser import FirefoxProfile, FirefoxProfileInfo

    profile_dir = tmp_path / "vitrin-profile"
    profile_dir.mkdir()
    monkeypatch.setattr(browser_module, "firefox_executable", lambda: tmp_path / "firefox.exe")
    browser = FirefoxProfile()
    browser.profile_dir = profile_dir
    browser.ensure_profile = lambda: True
    calls = []
    class Process:
        def wait(self, timeout):
            raise browser_module.subprocess.TimeoutExpired("firefox", timeout)
    monkeypatch.setattr(
        browser_module.subprocess, "Popen",
        lambda args, **kwargs: (calls.append((args, kwargs)) or Process()),
    )
    assert browser.open_eitaa_automation()
    args = calls[0][0]
    assert "-no-remote" in args
    assert "-profile" in args
    assert str(profile_dir) in args
    assert "--marionette" in args
    assert browser_module.EITAA_WEB in args


def test_ai_provider_probe_uses_current_package_version(monkeypatch):
    from vitrin_ai import __version__
    from vitrin_ai.browser import probe_ai_provider

    captured = {}

    class Response:
        status = 200
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            return False

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["agent"] = request.get_header("User-agent")
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr("vitrin_ai.browser.urllib.request.urlopen", fake_urlopen)
    assert probe_ai_provider("chatgpt", timeout=3) == (True, "پاسخ HTTP 200")
    assert captured["url"] == "https://chatgpt.com/"
    assert captured["agent"] == f"VitrinAI/{__version__} reachability-check"
    assert captured["timeout"] == 3

