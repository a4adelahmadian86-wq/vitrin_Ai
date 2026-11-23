from __future__ import annotations

import configparser
import os
import shutil
import subprocess
import urllib.request
import urllib.error
from dataclasses import dataclass
from pathlib import Path


EITAA_WEB = "https://web.eitaa.com/"
# Provider URLs are browser handoffs only; no site is automated or scraped.
AI_WEB_PROVIDERS = {
    "1xai": {
        "label": "1xAi — اعتبار رایگان ماهانه و مدل‌های مشخص",
        "url": "https://1xai.ir/chat-farsi",
        "quota": "پلن رایگان: ۱۰۰٬۰۰۰ تومان اعتبار چت در هر ۳۰ روز با سقف هفتگی ۳۰٬۰۰۰ تومان؛ مدل‌های سبک مشخص. پس از اتمام اعتبار هیچ هزینه‌ای مجاز نیست.",
        "privacy": "درگاه مستقل؛ متن گفتگو برای تولید پاسخ به سرویس‌دهنده مدل بالادستی فرستاده می‌شود. اطلاعات محرمانه یا داده مشتری را وارد نکن.",
        "evidence": "صفحه رسمی، نسخه وب، سه پیام آزمایشی روزانه بدون ثبت‌نام و سهمیه رایگان دوره‌ای را اعلام می‌کند؛ دسترسی ISP مالک باید آزموده شود.",
    },
    "afarinai": {
        "label": "آفرین AI — مدل رایگان با سقف مصرف ۳ ساعته",
        "url": "https://afarinai.ir/chat",
        "quota": "مدل رایگان با سقف مصرف هر ۳ ساعت و سقف هفتگی؛ مقدار مصرف در خود سایت نمایش داده می‌شود. بعد از سقف فقط صبر کن؛ اعتبار پولی مصرف نکن.",
        "privacy": "سرویس ثالث؛ طبق صفحه حریم خصوصی، پیام برای سرویس مدل انتخابی فرستاده می‌شود. اطلاعات محرمانه یا داده مشتری را وارد نکن.",
        "evidence": "سایت رسمی نسخه وب، شروع بدون ثبت‌نام و مدل رایگان دوره‌ای را اعلام می‌کند؛ دسترسی ISP مالک باید آزموده شود.",
    },
}
DEFAULT_AI_PROVIDER = "1xai"
DEFAULT_AI_PROVIDER = "globot"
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
        headers={"User-Agent": "VitrinAI/0.3.11 reachability-check"},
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
    """Use a profile registered in the user's existing Firefox installation.

    This adapter never creates a second Firefox installation or silently creates
    a profile. The owner can use Firefox's own Profile Manager and then select
    the registered profile in Vitrin. Browser credentials and private storage
    are never read.
    """

    def __init__(self, profile_name: str = PROFILE_NAME):
        self.profile_name = profile_name
        self.profile_dir = registered_profile_path(profile_name) or Path()
        self.executable = firefox_executable()
        self.last_error = ""

    def set_profile(self, name: str) -> bool:
        profile = next((p for p in list_registered_profiles() if p.name == name), None)
        if profile is None:
            self.last_error = f"نمایه «{name}» در Firefox ثبت نشده است."
            return False
        self.profile_name = profile.name
        self.profile_dir = profile.path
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
        if self.executable is None:
            self.last_error = "Firefox نصب‌شده پیدا نشد."
            return False
        profile = next((p for p in list_registered_profiles() if p.name == self.profile_name), None)
        if profile is None:
            self.last_error = (
                f"نمایه «{self.profile_name}» در Firefox فعلی ثبت نشده است. "
                "از دکمه «مدیریت نمایه‌های Firefox» استفاده کنید؛ ویترین خودش نمایه جداگانه نمی‌سازد."
            )
            return False
        self.profile_dir = profile.path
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
