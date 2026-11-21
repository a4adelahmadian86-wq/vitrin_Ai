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
