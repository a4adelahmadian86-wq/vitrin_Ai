from __future__ import annotations

import configparser
import os
import shutil
import subprocess
from pathlib import Path


EITAA_WEB = "https://web.eitaa.com/"
CHATGPT_WEB = "https://chatgpt.com/"
GROQ_CONSOLE = "https://console.groq.com/"
PROFILE_NAME = "Vitrin-AI"


def app_data_dir() -> Path:
    root = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(root) / "VitrinAI"


def firefox_executable() -> Path | None:
    candidates = [
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Mozilla Firefox" / "firefox.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Mozilla Firefox" / "firefox.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Mozilla Firefox" / "firefox.exe",
    ]
    found = shutil.which("firefox")
    if found:
        candidates.insert(0, Path(found))
    return next((p for p in candidates if p.is_file()), None)


def firefox_profiles_ini() -> Path:
    roaming = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(roaming) / "Mozilla" / "Firefox" / "profiles.ini"


def registered_profile_path(name: str, ini_path: Path | None = None) -> Path | None:
    ini_path = ini_path or firefox_profiles_ini()
    if not ini_path.is_file():
        return None
    parser = configparser.RawConfigParser()
    parser.read(ini_path, encoding="utf-8")
    base = ini_path.parent
    for section in parser.sections():
        if not section.lower().startswith("profile"):
            continue
        if parser.get(section, "Name", fallback="") != name:
            continue
        raw_path = parser.get(section, "Path", fallback="")
        if not raw_path:
            return None
        path = Path(raw_path)
        relative = parser.get(section, "IsRelative", fallback="1") == "1"
        return (base / path).resolve() if relative else path.resolve()
    return None


class FirefoxProfile:
    """Launch the registered, persistent Firefox profile named Vitrin-AI.

    The adapter opens visible pages only. It never reads cookies, passwords,
    tokens, browser databases, or private storage.
    """

    def __init__(self):
        self.profile_name = PROFILE_NAME
        self.profile_dir = app_data_dir() / "FirefoxProfiles" / PROFILE_NAME
        self.executable = firefox_executable()
        self.last_error = ""

    def ensure_profile(self) -> bool:
        if self.executable is None:
            self.last_error = "Firefox در مسیرهای معمول پیدا نشد."
            return False
        existing = registered_profile_path(self.profile_name)
        if existing is not None:
            self.profile_dir = existing
            return True
        self.profile_dir.parent.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.run(
                [str(self.executable), "-CreateProfile",
                 f"{self.profile_name} {self.profile_dir}"],
                check=True, capture_output=True, text=True, timeout=30,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            self.last_error = f"ساخت نمایه اختصاصی Firefox ناموفق بود: {exc}"
            return False
        existing = registered_profile_path(self.profile_name)
        if existing is None:
            self.last_error = "Firefox نمایه Vitrin-AI را در فهرست پروفایل‌ها ثبت نکرد."
            return False
        self.profile_dir = existing
        return True

    def open(self, url: str) -> bool:
        if not self.ensure_profile():
            return False
        try:
            subprocess.Popen(
                [str(self.executable), "-P", self.profile_name, "-new-tab", url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except OSError as exc:
            self.last_error = f"بازکردن Firefox ناموفق بود: {exc}"
            return False
