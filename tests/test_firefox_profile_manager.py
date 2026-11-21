from pathlib import Path

from vitrin_ai import browser


def test_list_registered_profiles_returns_all_profiles_and_default(tmp_path, monkeypatch):
    ini = tmp_path / "profiles.ini"
    ini.write_text(
        "[Profile0]\nName=default-release\nIsRelative=1\nPath=Profiles/main.default-release\nDefault=1\n\n"
        "[Profile1]\nName=Vitrin-AI\nIsRelative=1\nPath=Profiles/vitrin.default\n",
        encoding="utf-8",
    )
    profiles = browser.list_registered_profiles(ini)
    assert [item.name for item in profiles] == ["default-release", "Vitrin-AI"]
    assert profiles[0].is_default is True
    assert profiles[1].is_default is False
    assert profiles[1].path == (tmp_path / "Profiles" / "vitrin.default").resolve()


def test_missing_profile_is_not_created_automatically(tmp_path, monkeypatch):
    ini = tmp_path / "profiles.ini"
    ini.write_text("[Profile0]\nName=personal\nIsRelative=1\nPath=Profiles/personal\n", encoding="utf-8")
    monkeypatch.setattr(browser, "firefox_profiles_ini", lambda: ini)
    monkeypatch.setattr(browser, "firefox_executable", lambda: Path("firefox.exe"))
    profile = browser.FirefoxProfile("Vitrin-AI")
    assert profile.open("https://example.com/") is False
    assert "ثبت نشده است" in profile.last_error
    assert not (tmp_path / "VitrinAI").exists()


def test_profile_manager_uses_existing_firefox_executable(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(browser, "firefox_executable", lambda: tmp_path / "firefox.exe")
    monkeypatch.setattr(browser.subprocess, "Popen", lambda args, **kwargs: calls.append(args))
    profile = browser.FirefoxProfile()
    assert profile.open_profile_manager() is True
    assert calls == [[str(tmp_path / "firefox.exe"), "-no-remote", "-ProfileManager"]]


def test_selecting_registered_profile_updates_active_profile(tmp_path, monkeypatch):
    ini = tmp_path / "profiles.ini"
    ini.write_text(
        "[Profile0]\nName=Vitrin-AI\nIsRelative=1\nPath=Profiles/vitrin.default\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(browser, "firefox_profiles_ini", lambda: ini)
    monkeypatch.setattr(browser, "firefox_executable", lambda: tmp_path / "firefox.exe")
    profile = browser.FirefoxProfile("not-selected")
    assert profile.set_profile("Vitrin-AI") is True
    assert profile.profile_name == "Vitrin-AI"
    assert profile.profile_dir == (tmp_path / "Profiles" / "vitrin.default").resolve()
