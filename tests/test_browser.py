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


def test_open_public_research_is_disabled_without_launching_firefox(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai.browser import FirefoxProfile

    monkeypatch.setattr(browser_module, "firefox_executable", lambda: tmp_path / "firefox.exe")
    monkeypatch.setattr(
        browser_module.subprocess, "Popen",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("Firefox must not open for research")),
    )
    browser = FirefoxProfile()
    assert not browser.open_public_research("query")
    assert "HTTPS محدودشده" in browser.last_error


def test_open_rejects_arbitrary_public_pages(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai.browser import FirefoxProfile

    monkeypatch.setattr(browser_module, "firefox_executable", lambda: tmp_path / "firefox.exe")
    profile = FirefoxProfile()
    assert not profile.open("https://example.com/article")
    assert "دامنه رسمی ChatGPT" in profile.last_error


def test_open_rejects_non_http_url(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai.browser import FirefoxProfile

    monkeypatch.setattr(browser_module, "firefox_executable", lambda: tmp_path / "firefox.exe")
    profile = FirefoxProfile()
    assert not profile.open("javascript:alert(1)")
    assert "دامنه رسمی ChatGPT" in profile.last_error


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


def test_open_reuses_only_the_matching_marionette_profile(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai import eitaa as eitaa_module
    from vitrin_ai.browser import FirefoxProfile

    profile_dir = tmp_path / "Vitrin-AI"
    profile_dir.mkdir()
    calls = []

    class Probe:
        def close(self):
            pass

    class FakeMarionette:
        def __init__(self, timeout):
            self.profile_path = str(profile_dir)

        def connect(self):
            calls.append("connect")

        def start_session(self):
            calls.append("start_session")

        def open_new_tab(self):
            calls.append("new_tab")

        def navigate_ai_provider(self, url):
            calls.append(("navigate", url))

        def end_session(self):
            calls.append("end_session")

    monkeypatch.setattr(browser_module.socket, "create_connection", lambda *a, **k: Probe())
    monkeypatch.setattr(eitaa_module, "MarionetteClient", FakeMarionette)
    monkeypatch.setattr(
        browser_module.subprocess, "Popen",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("must reuse existing profile")),
    )
    browser = FirefoxProfile()
    browser.executable = tmp_path / "firefox.exe"
    browser.profile_dir = profile_dir
    browser.ensure_profile = lambda: True

    assert browser.open("https://chatgpt.com/")
    assert calls == [
        "connect", "start_session", "new_tab",
        ("navigate", "https://chatgpt.com/"), "end_session",
    ]


def test_open_refuses_marionette_owned_by_another_firefox_profile(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai import eitaa as eitaa_module
    from vitrin_ai.browser import FirefoxProfile

    profile_dir = tmp_path / "Vitrin-AI"
    other_profile = tmp_path / "personal.default"
    profile_dir.mkdir()
    other_profile.mkdir()

    class Probe:
        def close(self):
            pass

    class FakeMarionette:
        def __init__(self, timeout):
            self.profile_path = str(other_profile)

        def connect(self):
            pass

        def start_session(self):
            pass

        def end_session(self):
            pass

    monkeypatch.setattr(browser_module.socket, "create_connection", lambda *a, **k: Probe())
    monkeypatch.setattr(eitaa_module, "MarionetteClient", FakeMarionette)
    browser = FirefoxProfile()
    browser.executable = tmp_path / "firefox.exe"
    browser.profile_dir = profile_dir
    browser.ensure_profile = lambda: True

    assert not browser.open("https://chatgpt.com/")
    assert "نمایه دیگری" in browser.last_error


def test_open_launches_new_profile_with_marionette_enabled(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai.browser import FirefoxProfile

    profile_dir = tmp_path / "Vitrin-AI"
    profile_dir.mkdir()
    calls = []

    class ProbeProcess:
        def wait(self, timeout):
            raise browser_module.subprocess.TimeoutExpired("firefox", timeout)

    monkeypatch.setattr(
        browser_module.socket, "create_connection",
        lambda *a, **k: (_ for _ in ()).throw(OSError("port closed")),
    )
    monkeypatch.setattr(
        browser_module.subprocess, "Popen",
        lambda args, **kwargs: (calls.append(args) or ProbeProcess()),
    )
    browser = FirefoxProfile()
    browser.executable = tmp_path / "firefox.exe"
    browser.profile_dir = profile_dir
    browser.ensure_profile = lambda: True

    assert browser.open("https://chatgpt.com/")
    args = calls[0]
    assert "-no-remote" in args
    assert "-profile" in args
    assert str(profile_dir) in args
    assert "--marionette" in args
    assert "--marionette-port" in args




def test_locked_existing_profile_reports_how_to_reopen_it_for_controlled_use(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai.browser import FirefoxProfile

    class ExitedProcess:
        def wait(self, timeout):
            return 0

    monkeypatch.setattr(
        browser_module.subprocess,
        "Popen",
        lambda *args, **kwargs: ExitedProcess(),
    )
    browser = FirefoxProfile("personal-release", create_if_missing=False)
    browser.executable = tmp_path / "firefox.exe"
    browser.profile_dir = tmp_path / "Profiles" / "personal.default"

    assert not browser._launch_controlled_profile(
        "https://chatgpt.com/",
        failure_message="Firefox launch failed",
    )
    assert "personal-release" in browser.last_error
    assert "همه پنجره‌های Firefox را ببند" in browser.last_error



def test_open_launch_failure_names_the_selected_profile_and_recovery_step(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai import eitaa as eitaa_module
    from vitrin_ai.browser import FirefoxProfile

    class ExitedProcess:
        def wait(self, timeout):
            return 1

    monkeypatch.setattr(eitaa_module, "_validate_public_page_url", lambda url: url)
    monkeypatch.setattr(
        browser_module.socket,
        "create_connection",
        lambda *args, **kwargs: (_ for _ in ()).throw(OSError("port closed")),
    )
    monkeypatch.setattr(
        browser_module.subprocess,
        "Popen",
        lambda *args, **kwargs: ExitedProcess(),
    )
    browser = FirefoxProfile("personal-release", create_if_missing=False)
    browser.executable = tmp_path / "firefox.exe"
    browser.profile_dir = tmp_path / "Profiles" / "personal.default"
    browser.ensure_profile = lambda: True

    assert not browser.open("https://chatgpt.com/")
    assert "personal-release" in browser.last_error
    assert "همه پنجره‌های Firefox را ببندید" in browser.last_error

def test_custom_profile_missing_does_not_create_or_switch_to_another_profile(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai.browser import FirefoxProfile

    ini = tmp_path / "profiles.ini"
    ini.write_text(
        "[Profile0]\nName=default-release\nIsRelative=1\nPath=Profiles/personal.default\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(browser_module, "firefox_profiles_ini", lambda: ini)
    monkeypatch.setattr(browser_module, "firefox_executable", lambda: tmp_path / "firefox.exe")
    monkeypatch.setattr(
        browser_module.subprocess, "run",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not create a replacement profile")),
    )

    profile = FirefoxProfile("main")
    assert not profile.ensure_profile()
    assert "main" in profile.last_error
    assert "نمایه دیگری" not in profile.last_error


def test_firefox_profile_from_store_restores_selected_profile(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai.browser import FirefoxProfile

    ini = tmp_path / "profiles.ini"
    ini.write_text(
        "[Profile0]\nName=main\nIsRelative=1\nPath=Profiles/main.default\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(browser_module, "firefox_profiles_ini", lambda: ini)
    class Settings:
        def get_setting(self, key, default=""):
            assert key == "firefox_profile_name"
            return "main"

    profile = FirefoxProfile.from_store(Settings())
    assert profile.profile_name == "main"
    assert profile.profile_dir == (tmp_path / "Profiles" / "main.default").resolve()
    assert profile.create_if_missing is False




def test_firefox_profile_from_store_defaults_to_existing_default_profile(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai.browser import FirefoxProfile

    ini = tmp_path / "profiles.ini"
    (tmp_path / "Profiles" / "personal.default").mkdir(parents=True)
    ini.write_text(
        "[Profile0]\nName=personal-release\nIsRelative=1\nPath=Profiles/personal.default\nDefault=1\n"
        "[Profile1]\nName=Vitrin-AI\nIsRelative=1\nPath=Profiles/vitrin.default\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(browser_module, "firefox_profiles_ini", lambda: ini)

    class Settings:
        def get_setting(self, key, default=""):
            return ""

    profile = FirefoxProfile.from_store(Settings())

    assert profile.profile_name == "personal-release"
    assert profile.profile_dir == (tmp_path / "Profiles" / "personal.default").resolve()
    assert profile.create_if_missing is False

def test_firefox_profile_from_store_defaults_to_dedicated_vitrin_profile(tmp_path, monkeypatch):
    from vitrin_ai import browser as browser_module
    from vitrin_ai.browser import FirefoxProfile, PROFILE_NAME

    monkeypatch.setattr(browser_module, "firefox_profiles_ini", lambda: tmp_path / "profiles.ini")

    class Settings:
        def get_setting(self, key, default=""):
            return ""

    profile = FirefoxProfile.from_store(Settings())
    assert profile.profile_name == PROFILE_NAME
    assert profile.create_if_missing is True
