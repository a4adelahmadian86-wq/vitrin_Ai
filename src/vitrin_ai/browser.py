from __future__ import annotations

import configparser
import os
import shutil
import socket
import subprocess
import urllib.request
import urllib.error
from dataclasses import dataclass
from pathlib import Path


EITAA_WEB = "https://web.eitaa.com/"
# Provider URLs are browser handoffs only; no site is automated or scraped.
AI_WEB_PROVIDERS = {
    "chatgpt": {
        "label": "ChatGPT Web — گزینه اصلی رایگان",
        "url": "https://chatgpt.com/",
        "quota": "طرح Free: گفت‌وگوی متنی رایگان؛ سقف مدل‌ها و ابزارهای پیشرفته ممکن است تغییر کند. در صورت رسیدن به محدودیت، تا زمان بازنشانی صبر کن.",
        "privacy": "سرویس مستقیم OpenAI است. داده‌های واردشده تابع تنظیمات و سیاست داده ChatGPT هستند؛ اطلاعات محرمانه یا داده مشتری را بدون مجوز و بررسی تنظیمات حریم خصوصی وارد نکن.",
        "evidence": "صفحه رسمی OpenAI استفاده رایگان از ChatGPT و گفت‌وگوی متنی روزمره را اعلام می‌کند؛ سرعت و دسترسی مدل به ظرفیت و محدودیت حساب بستگی دارد. دسترسی شبکه مالک باید روی همین رایانه آزموده شود.",
    },
}
DEFAULT_AI_PROVIDER = "chatgpt"
PROFILE_NAME = "Vitrin-AI"


def probe_ai_provider(provider_id: str, timeout: float = 8.0) -> tuple[bool, str]:
    """Check only the provider landing page from this PC's current network.

    This is a reachability check, not a VPN detector or an endorsement. It does
    not submit mission data, sign in, or inspect the page content.
    """
    provider = AI_WEB_PROVIDERS.get(provider_id)
    if provider is None:
        return False, "سرویس‌دهنده ناشناخته است."
    request = urllib.request.Request(
        provider["url"],
        headers={"User-Agent": "VitrinAI/0.3.12 reachability-check"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            return 200 <= status < 400, f"پاسخ HTTP {status}"
    except urllib.error.HTTPError as exc:
        # A landing page that responds with 401/403/429 is reachable, but
        # may require sign-in or apply anti-bot/rate limits.
        return exc.code in {401, 403, 429}, f"سایت پاسخ داد: HTTP {exc.code} (نیازمند بررسی ورود/محدودیت)"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return False, f"دسترسی برقرار نشد: {exc}"


def app_data_dir() -> Path:
    root = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(root) / "VitrinAI"


def firefox_executable() -> Path | None:
    """Find the installed Firefox executable; do not create or copy a browser installation."""
    candidates: list[Path] = []
    for env_name, fallback in (
        ("PROGRAMFILES", r"C:\Program Files"),
        ("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
    ):
        value = os.environ.get(env_name)
        if value or os.name == "nt":
            candidates.append(Path(value or fallback) / "Mozilla Firefox" / "firefox.exe")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "Mozilla Firefox" / "firefox.exe")
    found = shutil.which("firefox") or shutil.which("firefox.exe")
    if found:
        candidates.insert(0, Path(found))
    return next((p for p in candidates if p.is_file()), None)


def firefox_profiles_ini() -> Path:
    roaming = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(roaming) / "Mozilla" / "Firefox" / "profiles.ini"


@dataclass(frozen=True)
class FirefoxProfileInfo:
    name: str
    path: Path
    is_default: bool = False


def list_registered_profiles(ini_path: Path | None = None) -> list[FirefoxProfileInfo]:
    """Read profiles registered by the user's installed Firefox, without modifying them."""
    ini_path = ini_path or firefox_profiles_ini()
    if not ini_path.is_file():
        return []
    parser = configparser.RawConfigParser()
    try:
        parser.read(ini_path, encoding="utf-8")
    except (OSError, configparser.Error, UnicodeError):
        return []
    base = ini_path.parent
    profiles: list[FirefoxProfileInfo] = []
    for section in parser.sections():
        if not section.lower().startswith("profile"):
            continue
        name = parser.get(section, "Name", fallback="").strip()
        raw_path = parser.get(section, "Path", fallback="").strip()
        if not name or not raw_path:
            continue
        path = Path(raw_path)
        relative = parser.get(section, "IsRelative", fallback="1") == "1"
        resolved = (base / path).resolve() if relative else path.resolve()
        is_default = parser.get(section, "Default", fallback="0") == "1"
        profiles.append(FirefoxProfileInfo(name=name, path=resolved, is_default=is_default))
    return profiles


def registered_profile_path(name: str, ini_path: Path | None = None) -> Path | None:
    return next((p.path for p in list_registered_profiles(ini_path) if p.name == name), None)


class FirefoxProfile:
    """Use the Firefox profile explicitly selected by the owner.

    Only the dedicated Vitrin-AI profile may be created automatically. A saved
    custom profile must already exist; if it disappears, fail closed instead of
    silently creating or switching to a different profile.
    """

    def __init__(
        self, profile_name: str = PROFILE_NAME, *, create_if_missing: bool | None = None
    ):
        self.profile_name = profile_name
        self.create_if_missing = (
            profile_name == PROFILE_NAME if create_if_missing is None else create_if_missing
        )
        self.profile_dir = registered_profile_path(profile_name) or Path()
        self.executable = firefox_executable()
        self.last_error = ""

    @classmethod
    def from_store(cls, store) -> "FirefoxProfile":
        saved_name = str(store.get_setting("firefox_profile_name", "") or "").strip()
        if saved_name:
            return cls(saved_name, create_if_missing=False)

        # Reuse the owner's existing default Firefox profile so an already
        # authenticated ChatGPT session is available. If Firefox has no
        # unambiguous default (or no profiles at all), retain the isolated
        # Vitrin-AI fallback rather than guessing between multiple profiles.
        profiles = list_registered_profiles()
        default_profile = next(
            (profile for profile in profiles if profile.is_default and profile.path.is_dir()),
            None,
        )
        if default_profile is None and len(profiles) == 1 and profiles[0].path.is_dir():
            default_profile = profiles[0]
        if default_profile is not None:
            return cls(default_profile.name, create_if_missing=False)
        return cls(PROFILE_NAME, create_if_missing=True)

    def set_profile(self, name: str) -> bool:
        profile = next((p for p in list_registered_profiles() if p.name == name), None)
        if profile is None:
            self.last_error = f"نمایه «{name}» در Firefox ثبت نشده است."
            return False
        self.profile_name = profile.name
        self.profile_dir = profile.path
        self.create_if_missing = profile.name == PROFILE_NAME
        self.last_error = ""
        return True

    def refresh_profiles(self) -> list[FirefoxProfileInfo]:
        return list_registered_profiles()

    def open_profile_manager(self) -> bool:
        if self.executable is None:
            self.last_error = "Firefox نصب‌شده پیدا نشد. لطفاً نصب فعلی Firefox را بررسی کنید."
            return False
        try:
            subprocess.Popen(
                [str(self.executable), "-no-remote", "-ProfileManager"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except OSError as exc:
            self.last_error = f"مدیر نمایه‌های Firefox باز نشد: {exc}"
            return False

    def ensure_profile(self) -> bool:
        """Ensure the dedicated profile exists without touching the user's default profile."""
        if self.executable is None:
            self.last_error = "Firefox نصب‌شده پیدا نشد."
            return False

        profile = next((p for p in list_registered_profiles() if p.name == self.profile_name), None)
        if profile is None:
            if not self.create_if_missing or self.profile_name != PROFILE_NAME:
                self.last_error = (
                    f"نمایه ذخیره‌شده «{self.profile_name}» در Firefox ثبت نشده است یا پیدا نمی‌شود. "
                    "از تنظیمات یک نمایه موجود را انتخاب کن یا نمایه اختصاصی Vitrin-AI را بساز."
                )
                return False
            profile_root = firefox_profiles_ini().parent / "Profiles"
            profile_path = profile_root / "vitrin-ai"
            try:
                profile_root.mkdir(parents=True, exist_ok=True)
                completed = subprocess.run(
                    [str(self.executable), "-no-remote", "-CreateProfile", f"{self.profile_name} {profile_path}"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=30,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                self.last_error = f"ساخت نمایه اختصاصی Firefox ناموفق بود: {exc}"
                return False

            profile = next((p for p in list_registered_profiles() if p.name == self.profile_name), None)
            if profile is None or not profile.path.is_dir():
                detail = (completed.stderr or completed.stdout or "").strip()
                self.last_error = (
                    "Firefox نتوانست نمایه اختصاصی «Vitrin-AI» را ثبت کند. "
                    + (f"جزئیات: {detail}" if detail else "نصب Firefox و دسترسی پوشه پروفایل را بررسی کنید.")
                )
                return False

        self.profile_dir = profile.path
        self.last_error = ""
        return True

    def _port_is_open(self) -> bool:
        try:
            probe = socket.create_connection(("127.0.0.1", 2828), timeout=0.2)
            probe.close()
            return True
        except OSError:
            return False

    def _open_in_existing_profile(self, url: str, *, navigation: str) -> bool:
        """Reuse only a Marionette session whose moz:profile matches the selected profile."""
        from .eitaa import MarionetteClient, _validate_public_page_url

        client = MarionetteClient(timeout=3.0)
        try:
            client.connect()
            client.start_session()
            reported = client.profile_path
            if not reported:
                raise RuntimeError(
                    "Firefox نشست خود را بدون شناسه moz:profile گزارش کرد؛ "
                    "برای جلوگیری از اتصال به نمایه اشتباه، استفاده مجدد مسدود شد."
                )
            expected_path = os.path.normcase(str(self.profile_dir.resolve()))
            actual_path = os.path.normcase(str(Path(reported).resolve()))
            if actual_path != expected_path:
                raise RuntimeError(
                    "درگاه Marionette متعلق به نمایه دیگری از Firefox است؛ "
                    "ویترین به آن متصل نشد."
                )
            client.open_new_tab()
            if navigation == "eitaa":
                client.navigate(EITAA_WEB)
            elif navigation == "research":
                client.navigate_public_research(url)
            elif navigation == "ai":
                client.navigate_ai_provider(url)
            else:
                _validate_public_page_url(url)
                client.navigate_public_page(url)
            self.last_error = ""
            return True
        except Exception as exc:
            self.last_error = f"استفاده از نشست کنترل‌شده Firefox ناموفق بود: {exc}"
            return False
        finally:
            client.end_session()

    def _launch_controlled_profile(self, url: str, *, failure_message: str) -> bool:
        try:
            process = subprocess.Popen(
                [
                    str(self.executable), "-no-remote", "-profile", str(self.profile_dir),
                    "--marionette", "--marionette-port", "2828", "-new-window", url,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                return_code = process.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                self.last_error = ""
                return True
            if return_code not in (0, None):
                self.last_error = failure_message
                return False
            self.last_error = (
                f"Firefox نتوانست نمایه «{self.profile_name}» را در حالت کنترل‌شده باز کند. "
                "اگر این نمایه در Firefox باز است، همه پنجره‌های Firefox را ببند و دوباره تلاش کن؛ "
                "ویترین همان نمایه را با کنترل‌گر محلی باز می‌کند."
            )
            return False
        except OSError as exc:
            self.last_error = f"اجرای Firefox در حالت کنترل‌شده ناموفق بود: {exc}"
            return False

    def open_eitaa_automation(self) -> bool:
        """Open Eitaa in the selected profile, reusing it only after profile identity verification."""
        if self.executable is None:
            self.last_error = "Firefox نصب‌شده پیدا نشد."
            return False
        if not self.ensure_profile():
            return False
        if self._port_is_open():
            return self._open_in_existing_profile(EITAA_WEB, navigation="eitaa")
        return self._launch_controlled_profile(
            EITAA_WEB,
            failure_message=(
                f"Firefox نتوانست نمایه «{self.profile_name}» را برای اتصال کنترل‌شده باز کند. "
                "اگر این نمایه باز است، همه پنجره‌های Firefox را ببندید و دوباره تلاش کنید."
            ),
        )

    def open_public_research(self, query: str | None = None) -> bool:
        """Open public research in a new tab of the selected controlled profile."""
        from .research import build_search_url

        if self.executable is None:
            self.last_error = "Firefox نصب‌شده پیدا نشد."
            return False
        if not self.ensure_profile():
            return False
        url = build_search_url(query or "بازار کسب و کارهای کوچک ایران")
        if self._port_is_open():
            return self._open_in_existing_profile(url, navigation="research")
        return self._launch_controlled_profile(
            url,
            failure_message=(
                f"Firefox نتوانست نمایه «{self.profile_name}» را برای تحقیق عمومی باز کند. "
                "اگر این نمایه باز است، همه پنجره‌های Firefox را ببندید و دوباره تلاش کنید."
            ),
        )

    def open(self, url: str) -> bool:
        """Open only the explicitly configured official AI provider origin."""
        from .eitaa import _is_official_ai_provider_url

        if not _is_official_ai_provider_url(url):
            self.last_error = "Vitrin فقط اجازه بازکردن دامنه رسمی ChatGPT را دارد."
            return False
        if self.executable is None:
            self.last_error = "Firefox نصب‌شده پیدا نشد."
            return False
        if not self.ensure_profile():
            return False
        if self._port_is_open():
            return self._open_in_existing_profile(url, navigation="ai")
        return self._launch_controlled_profile(
            url,
            failure_message=(
                f"Firefox نتوانست نمایه «{self.profile_name}» را برای بازکردن صفحه آماده کند. "
                "اگر این نمایه باز است، همه پنجره‌های Firefox را ببندید و دوباره تلاش کنید."
            ),
        )
