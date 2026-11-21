from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


EITAA_WEB = "https://web.eitaa.com/"
CHATGPT_WEB = "https://chatgpt.com/"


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


class FirefoxProfile:
    """Open the installed Firefox with one persistent, dedicated Vitrin-AI profile.

    This adapter launches visible web pages only. It never reads cookies, passwords,
    tokens, browser databases, or private storage.
    """

    def __init__(self):
        self.profile_dir = app_data_dir() / "FirefoxProfile"
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self.executable = firefox_executable()

    def open(self, url: str) -> bool:
        if self.executable is None:
            return False
        # Passing the same explicit profile path makes Firefox reuse this profile.
        # The profile is separate from the owner's normal Firefox profile.
        subprocess.Popen(
            [str(self.executable), "-profile", str(self.profile_dir), "-new-tab", url],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
