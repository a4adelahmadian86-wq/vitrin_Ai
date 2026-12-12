"""Owner-supervised Eitaa Web inbox primitives over the installed Firefox.

This module never reads browser profile files, cookies, passwords or tokens.
It only inspects the currently visible DOM in a Firefox session explicitly
started with Marionette enabled. Eitaa's live DOM selectors must be validated
against the owner's current Eitaa Web version before enabling ingestion.
"""
from __future__ import annotations

import json
import socket
import re
import hashlib
import ipaddress
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlparse





_BLOCKED_PUBLIC_HOST_SUFFIXES = (
    ".local", ".localhost", ".internal", ".test", ".example",
    ".invalid", ".onion", ".home.arpa", ".lan", ".intranet",
)


def _validate_public_page_url(raw_url: str):
    """Reject non-public URL targets and hostnames resolving to non-global IPs."""
    from urllib.parse import urlparse

    if not isinstance(raw_url, str) or not raw_url or len(raw_url) > 2048:
        raise ValueError("نشانی صفحه عمومی معتبر نیست.")
    try:
        parsed = urlparse(raw_url)
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except ValueError as exc:
        raise ValueError("نشانی صفحه عمومی معتبر نیست.") from exc
    if (parsed.scheme.lower() != "https" or not host or parsed.username or parsed.password
            or port not in (None, 443) or host == "localhost"
            or host.endswith(_BLOCKED_PUBLIC_HOST_SUFFIXES)
            or not re.fullmatch(
                r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",
                host,
            )):
        raise ValueError("مرور صفحه فقط برای نشانی عمومی HTTPS مجاز است.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        try:
            resolved = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise ValueError("میزبان صفحه عمومی به IP قابل‌بررسی تبدیل نشد؛ مرور متوقف شد.") from exc
        addresses = set()
        for item in resolved:
            try:
                addresses.add(ipaddress.ip_address(item[4][0]))
            except (ValueError, IndexError, TypeError):
                raise ValueError("پاسخ DNS میزبان صفحه عمومی معتبر نیست.")
        if not addresses or any(not address.is_global for address in addresses):
            raise ValueError("میزبان صفحه عمومی به IP خصوصی/رزروشده اشاره می‌کند؛ مرور متوقف شد.")
    else:
        if not address.is_global:
            raise ValueError("نشانی IP خصوصی/رزروشده برای مرور عمومی مجاز نیست.")
    return parsed


def _is_public_research_url(raw_url: str) -> bool:
    """Accept only the exact HTTPS DuckDuckGo HTML search endpoint."""
    if not isinstance(raw_url, str) or not raw_url or len(raw_url) > 2048:
        return False
    try:
        parsed = urlparse(raw_url)
        return (
            parsed.scheme.lower() == "https"
            and parsed.hostname is not None
            and parsed.hostname.lower() == "html.duckduckgo.com"
            and parsed.port in (None, 443)
            and parsed.username is None
            and parsed.password is None
            and parsed.path == "/html/"
        )
    except ValueError:
        return False


def _is_official_ai_provider_url(raw_url: str) -> bool:
    """Accept only the exact official ChatGPT/OpenAI web origins."""
    if not isinstance(raw_url, str) or not raw_url or len(raw_url) > 2048:
        return False
    try:
        parsed = urlparse(raw_url)
        return (
            parsed.scheme.lower() == "https"
            and parsed.hostname is not None
            and parsed.hostname.lower().rstrip(".") in {
                "chatgpt.com", "chat.openai.com", "auth.openai.com"
            }
            and parsed.port in (None, 443)
            and parsed.username is None
            and parsed.password is None
        )
    except ValueError:
        return False


def _is_official_eitaa_url(raw_url: str) -> bool:
    """Accept only the exact HTTPS origin used by Eitaa Web."""
    if not isinstance(raw_url, str) or not raw_url or len(raw_url) > 2048:
        return False
    try:
        parsed = urlparse(raw_url)
        return (
            parsed.scheme.lower() == "https"
            and parsed.hostname is not None
            and parsed.hostname.lower().rstrip(".") == "web.eitaa.com"
            and parsed.port in (None, 443)
            and parsed.username is None
            and parsed.password is None
        )
    except ValueError:
        return False


class EitaaConnectionError(RuntimeError):
    """Firefox Marionette is unavailable or returned an unexpected response."""


class EitaaPageError(RuntimeError):
    """The active Firefox page is not a usable Eitaa Web page."""


@dataclass(frozen=True)
class VisibleMessage:
    message_id: str
    conversation: str
    sender: str
    text: str
    timestamp: str = ""
    kind: str = "unknown"


@dataclass(frozen=True)
class MessageAssessment:
    category: str
    urgency: str
    needs_reply: bool
    reason: str
    method: str = "rules-v1"


class MarionetteClient:
    """Small synchronous Marionette protocol client; no third-party dependency."""

    def __init__(self, host: str = "127.0.0.1", port: int = 2828, timeout: float = 5.0):
        self.host, self.port, self.timeout = host, port, timeout
        self.sock: socket.socket | None = None
        self._next_id = 1
        self.session_id: str | None = None
        self.profile_path: str | None = None

    def connect(self) -> dict[str, Any]:
        if self.sock is not None:
            raise EitaaConnectionError("اتصال Firefox از قبل برقرار است.")
        try:
            sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
            sock.settimeout(self.timeout)
            self.sock = sock
            greeting = self._receive()
        except OSError as exc:
            self.close()
            raise EitaaConnectionError(
                "به کنترل‌گر داخلی Firefox متصل نشدیم. Firefox باید با قابلیت Marionette "
                "و فقط با نمایه Vitrin-AI اجرا شده باشد."
            ) from exc
        if not isinstance(greeting, dict) or greeting.get("applicationType") != "gecko":
            self.close()
            raise EitaaConnectionError("پاسخ Firefox معتبر نیست؛ اتصال ایمن متوقف شد.")
        return greeting

    def _receive(self) -> Any:
        if self.sock is None:
            raise EitaaConnectionError("اتصال Firefox برقرار نیست.")
        prefix = bytearray()
        while True:
            char = self.sock.recv(1)
            if not char:
                raise EitaaConnectionError("اتصال Firefox هنگام دریافت پاسخ قطع شد.")
            if char == b":":
                break
            if not char.isdigit() or len(prefix) > 9:
                raise EitaaConnectionError("قالب پیام Marionette معتبر نیست.")
            prefix.extend(char)
        if not prefix:
            raise EitaaConnectionError("طول پیام Marionette خالی است.")
        length = int(prefix.decode("ascii"))
        if length > 8_000_000:
            raise EitaaConnectionError("پاسخ Firefox بیش از حد بزرگ است.")
        body = bytearray()
        while len(body) < length:
            chunk = self.sock.recv(min(65536, length - len(body)))
            if not chunk:
                raise EitaaConnectionError("پاسخ Firefox ناقص دریافت شد.")
            body.extend(chunk)
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise EitaaConnectionError("پاسخ Firefox قابل خواندن نیست.") from exc

    def _send(self, value: list[Any]) -> None:
        if self.sock is None:
            raise EitaaConnectionError("اتصال Firefox برقرار نیست.")
        body = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.sock.sendall(str(len(body)).encode("ascii") + b":" + body)

    def command(self, name: str, params: dict[str, Any] | None = None) -> Any:
        message_id = self._next_id
        self._next_id += 1
        self._send([0, message_id, name, params or {}])
        response = self._receive()
        if not isinstance(response, list) or len(response) != 4 or response[0] != 1:
            raise EitaaConnectionError("ساختار پاسخ Firefox معتبر نیست.")
        if response[1] != message_id:
            raise EitaaConnectionError("شناسه پاسخ Firefox با درخواست مطابقت ندارد.")
        if response[2] is not None:
            error = response[2]
            detail = error.get("message", "خطای نامشخص") if isinstance(error, dict) else str(error)
            raise EitaaConnectionError(f"Firefox درخواست را نپذیرفت: {detail}")
        return response[3]

    def start_session(self) -> None:
        result = self.command("WebDriver:NewSession", {})
        self.session_id = result.get("sessionId") if isinstance(result, dict) else None
        capabilities = result.get("capabilities", {}) if isinstance(result, dict) else {}
        self.profile_path = (
            str(capabilities.get("moz:profile") or "").strip() or None
            if isinstance(capabilities, dict) else None
        )
        if not self.session_id:
            raise EitaaConnectionError("Firefox نشست کنترل معتبری ایجاد نکرد.")

    def open_new_tab(self) -> str:
        if not self.session_id:
            raise EitaaConnectionError("نشست Firefox آغاز نشده است.")
        result = self.command("WebDriver:NewWindow", {"type": "tab"})
        handle = result.get("handle") if isinstance(result, dict) else None
        if not handle:
            raise EitaaConnectionError("Firefox نتوانست زبانه جدیدی برای ویترین باز کند.")
        self.command("WebDriver:SwitchToWindow", {"handle": handle})
        return str(handle)

    def navigate(self, url: str) -> None:
        if not _is_official_eitaa_url(url):
            raise ValueError("Vitrin فقط اجازه بازکردن دامنه رسمی وب ایتا را دارد.")
        self.command("WebDriver:Navigate", {"url": url})

    def navigate_ai_provider(self, url: str) -> None:
        """Navigate only within official ChatGPT/OpenAI web origins."""
        if not _is_official_ai_provider_url(url):
            raise ValueError("Vitrin فقط اجازه بازکردن دامنه رسمی ChatGPT را دارد.")
        self.command("WebDriver:Navigate", {"url": url})
        current = self.execute_script("return window.location.href;")
        if not _is_official_ai_provider_url(str(current or "")):
            raise ValueError(
                "صفحه ChatGPT پس از هدایت از دامنه رسمی خارج شد؛ برای جلوگیری از ارسال متن، عملیات متوقف شد."
            )

    def navigate_public_research(self, url: str) -> None:
        """Navigate only to the allowlisted public search UI and reject off-site redirects."""
        if not _is_public_research_url(url):
            raise ValueError("مرور عمومی فقط از صفحه جست‌وجوی مجاز DuckDuckGo امکان‌پذیر است.")
        self.command("WebDriver:Navigate", {"url": url})
        current = self.execute_script("return window.location.href;")
        if not _is_public_research_url(str(current or "")):
            raise ValueError(
                "صفحه جست‌وجوی عمومی پس از هدایت از دامنه یا مسیر مجاز خارج شد؛ "
                "برای جلوگیری از خواندن صفحه ناخواسته، تحقیق متوقف شد."
            )

    def navigate_public_page(self, url: str) -> None:
        """Fail closed: arbitrary web pages are not opened in the owner's Firefox profile.

        A pre-navigation DNS check cannot constrain Firefox's independent DNS
        resolution, redirects, scripts or subresource requests. Until a
        request-enforcing network proxy is implemented, public search snippets
        may be used but arbitrary result pages are not navigated.
        """
        raise ValueError(
            "بازکردن صفحات عمومی دلخواه در Firefox فعلاً غیرفعال است؛ "
            "بررسی اولیه DNS جلوی تغییرمسیر یا درخواست‌های داخلی صفحه را نمی‌گیرد. "
            "تحقیق فقط از نتایج جست‌وجوی مجاز و متن‌های قابل‌مشاهده همان صفحه انجام می‌شود."
        )


    def execute_script(self, script: str, args: list[Any] | None = None) -> Any:
        """Execute a script in the current visible page with explicit WebDriver arguments."""
        if not self.session_id:
            raise EitaaConnectionError("نشست Firefox آغاز نشده است.")
        if args is not None and not isinstance(args, list):
            raise TypeError("آرگومان‌های اسکریپت باید فهرست باشند.")
        result = self.command(
            "WebDriver:ExecuteScript",
            {"script": script, "args": args or [], "newSandbox": True},
        )
        return result.get("value") if isinstance(result, dict) else result

    def close(self) -> None:
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
        self.session_id = None
        self.profile_path = None

    def end_session(self) -> None:
        if self.sock is None:
            return
        if self.session_id:
            try:
                self.command("WebDriver:DeleteSession", {})
            except (EitaaConnectionError, OSError):
                pass
        self.close()

    def __enter__(self) -> "MarionetteClient":
        self.connect()
        self.start_session()
        return self

    def __exit__(self, *_: object) -> None:
        self.end_session()


# This deliberately reads only visible message-like nodes. Selectors are a
# compatibility starting point, not a claim that Eitaa's current DOM is verified.
VISIBLE_MESSAGES_SCRIPT = r"""
return (() => {
  const selectors = [
    '[data-message-id]', '[data-mid]', '.im_message_wrap',
    '.im_message_outer_wrap', '.message'
  ];
  const nodes = [...new Set(selectors.flatMap(s => [...document.querySelectorAll(s)]))];
  const visible = el => {
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.display !== 'none' &&
      s.visibility !== 'hidden' && el.innerText && el.innerText.trim();
  };
  return nodes.filter(visible).slice(-300).map((el, i) => ({
    message_id: el.getAttribute('data-message-id') || el.getAttribute('data-mid') ||
      el.id || ('visible-' + i),
    conversation: el.closest('[data-peer-id], [data-chat-id]')?.getAttribute('data-peer-id') ||
      el.closest('[data-peer-id], [data-chat-id]')?.getAttribute('data-chat-id') || '',
    sender: el.querySelector('.im_message_author, .message-author, [data-sender]')?.innerText?.trim() || '',
    text: (el.querySelector('.im_message_text, .message-text, [data-message-text]') || el).innerText.trim(),
    timestamp: el.querySelector('time, [data-timestamp]')?.getAttribute('datetime') ||
      el.querySelector('time, [data-timestamp]')?.innerText?.trim() || '',
    kind: el.closest('[data-peer-id]') ? 'private_or_group' :
      (el.closest('[data-chat-id]') ? 'chat' : 'unknown')
  })).filter(m => m.text);
})();
"""


def parse_visible_messages(payload: Any) -> list[VisibleMessage]:
    if not isinstance(payload, list):
        raise EitaaPageError("ساختار پیام‌های قابل مشاهده ایتا شناسایی نشد.")
    messages: list[VisibleMessage] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        messages.append(VisibleMessage(
            message_id=str(item.get("message_id") or ""),
            conversation=str(item.get("conversation") or ""),
            sender=str(item.get("sender") or ""),
            text=text[:12000],
            timestamp=str(item.get("timestamp") or ""),
            kind=str(item.get("kind") or "unknown"),
        ))
    return messages


def assess_message(text: str) -> MessageAssessment:
    """Transparent Persian keyword triage; not an LLM or semantic understanding."""
    normalized = re.sub(r"\s+", " ", (text or "").strip().lower())
    if not normalized:
        return MessageAssessment("empty", "low", False, "متن پیام خالی است.")
    spam = ("تبلیغات", "کسب درآمد تضمینی", "روی لینک کلیک", "جایزه رایگان", "ربات افزایش")
    urgent = ("فوری", "اضطراری", "امروز", "همین الان", "سریع")
    question = ("؟", "?", "لطفا", "لطفاً", "میخواهم", "می‌خواهم", "چطور", "چگونه",
                "قیمت", "هزینه", "سفارش", "خرید", "ثبت نام", "ثبت‌نام", "مشکل")
    if any(token in normalized for token in spam):
        return MessageAssessment("spam_candidate", "low", False, "عبارت‌های رایج تبلیغاتی دیده شد؛ بازبینی انسانی لازم است.")
    is_urgent = any(token in normalized for token in urgent)
    if any(token in normalized for token in question):
        return MessageAssessment("customer_request", "high" if is_urgent else "normal", True,
                                 "نشانه پرسش یا درخواست در متن دیده شد.")
    if is_urgent:
        return MessageAssessment("needs_review", "high", True, "عبارت فوریت دیده شد؛ معنی پیام باید بررسی شود.")
    return MessageAssessment("general", "normal", False, "نشانه قطعی درخواست در قواعد ساده پیدا نشد.")


def format_visible_message_preview(messages: list[VisibleMessage], *, limit: int = 5) -> str:
    """Render a bounded local-only sample for owner verification."""
    if not messages:
        return "هیچ پیام قابل‌مشاهده‌ای برای نمونه‌برداری وجود ندارد."
    rows = []
    for index, message in enumerate(messages[:max(1, min(int(limit), 10))], start=1):
        rows.append(
            f"{index}) گفتگو: {message.conversation or 'شناسه نامشخص'}\n"
            f"فرستنده: {message.sender or 'نامشخص'} | زمان: {message.timestamp or 'نامشخص'}\n"
            f"متن: {message.text[:280]}"
        )
    return "\n\n".join(rows)


def ingest_visible_messages_with_owner_acceptance(
    inbox: "EitaaInbox",
    messages: list[VisibleMessage],
    *,
    accepted_version: str | None,
    current_version: str,
    confirm: Callable[[str], bool],
    persist_acceptance: Callable[[str], None],
) -> dict[str, Any]:
    """Require a version-scoped owner check before persisting visible DOM data."""
    if not messages:
        return {"inserted": 0, "duplicates": 0, "accepted": False}
    if accepted_version != current_version:
        preview = format_visible_message_preview(messages, limit=5)
        if not confirm(preview):
            return {"inserted": 0, "duplicates": 0, "accepted": False}
        counts = inbox.ingest(messages)
        persist_acceptance(current_version)
        return {**counts, "accepted": True}
    counts = inbox.ingest(messages)
    return {**counts, "accepted": True}


def inspect_eitaa_page(client: MarionetteClient) -> list[VisibleMessage]:
    state = client.execute_script(
        "return {url: location.href, title: document.title, ready: document.readyState};"
    )
    if not isinstance(state, dict) or not _is_official_eitaa_url(str(state.get("url", ""))):
        raise EitaaPageError("صفحه فعال Firefox وب ایتا نیست؛ هیچ داده‌ای خوانده نشد.")
    if state.get("ready") not in {"interactive", "complete"}:
        raise EitaaPageError("صفحه ایتا هنوز آماده نیست؛ چند لحظه بعد دوباره تلاش کنید.")
    return parse_visible_messages(client.execute_script(VISIBLE_MESSAGES_SCRIPT))


# Channel diagnostics deliberately inspect only page chrome and channel header metadata.
# They never read message bubbles, conversation history, private inbox contents, or composer text.
CHANNEL_PAGE_STATUS_SCRIPT = r"""
return (() => {
  const visible = el => {
    if (!el) return false;
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.display !== 'none' && s.visibility !== 'hidden';
  };
  const firstVisible = selectors => {
    for (const selector of selectors) {
      const el = [...document.querySelectorAll(selector)].find(visible);
      if (el) return el;
    }
    return null;
  };
  const login = firstVisible([
    '#auth-pages', '.auth-form', 'input[name="phone_number"]',
    'input[type="tel"]', '.login-form'
  ]);
  const header = firstVisible([
    '.chat-info .peer-title', '.chat-info-container .peer-title',
    '.topbar .peer-title', '.chat-title', '.peer-title'
  ]);
  const channelMarker = firstVisible([
    '[data-peer-type="channel"]', '.is-channel', '.channel-view',
    '.chat-info.is-channel', '.peer-title.is-channel'
  ]);
  const appShell = firstVisible(['#main', '.app-main', '.page-wrap', '.layout']);
  const channelVerified = !!header && !!channelMarker && visible(channelMarker);
  // Do not read or expose a private conversation's header or peer identifier.
  const title = channelVerified && header
    ? (header.innerText || header.getAttribute('title') || '').trim().slice(0, 180) : '';
  const channelId = channelVerified && header
    ? (header.closest('[data-peer-id]')?.getAttribute('data-peer-id') ||
       header.closest('[data-chat-id]')?.getAttribute('data-chat-id') || '')
    : '';
  return {
    url: location.href,
    title: document.title || '',
    ready: document.readyState,
    login_required: !!login && visible(login),
    app_shell_visible: !!appShell,
    chat_header_visible: !!header,
    channel_marker_visible: channelVerified,
    channel_title: title,
    channel_id: channelId,
    // Presence only; no text or value is read from the composer.
    composer_visible: !!firstVisible([
      '.input-message-input', '.composer_rich_textarea',
      '[contenteditable="true"][data-placeholder]'
    ])
  };
})();
"""


def inspect_eitaa_channel_page(client: MarionetteClient) -> dict[str, Any]:
    """Inspect only Eitaa page identity and visible channel chrome; never read messages."""
    state = client.execute_script(CHANNEL_PAGE_STATUS_SCRIPT)
    if not isinstance(state, dict) or not _is_official_eitaa_url(str(state.get("url", ""))):
        raise EitaaPageError("صفحه فعال Firefox وب ایتا نیست؛ هیچ داده‌ای خوانده نشد.")
    if state.get("ready") not in {"interactive", "complete"}:
        raise EitaaPageError("صفحه ایتا هنوز آماده نیست؛ چند لحظه بعد دوباره بررسی کنید.")
    channel_verified = bool(
        state.get("chat_header_visible") and state.get("channel_marker_visible")
        and state.get("channel_title")
    )
    return {
        "page_title": str(state.get("title") or "")[:180],
        "login_required": bool(state.get("login_required")),
        "app_shell_visible": bool(state.get("app_shell_visible")),
        "chat_header_visible": bool(state.get("chat_header_visible")),
        "channel_marker_visible": bool(state.get("channel_marker_visible")),
        # Never surface private conversation titles or peer IDs in diagnostics.
        "channel_title": str(state.get("channel_title") or "")[:180] if channel_verified else "",
        "channel_id": str(state.get("channel_id") or "")[:120] if channel_verified else "",
        "composer_visible": bool(state.get("composer_visible")),
        "channel_verified": channel_verified,
    }


class EitaaInbox:
    """Deduplicated local inbox records; never performs network or send actions."""

    def __init__(self, store):
        self.store = store
        self.db = store.db
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS eitaa_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_key TEXT NOT NULL UNIQUE,
            conversation_id TEXT NOT NULL DEFAULT '',
            sender TEXT NOT NULL DEFAULT '',
            body TEXT NOT NULL,
            received_at TEXT NOT NULL DEFAULT '',
            conversation_kind TEXT NOT NULL DEFAULT 'unknown',
            category TEXT NOT NULL,
            urgency TEXT NOT NULL,
            needs_reply INTEGER NOT NULL CHECK(needs_reply IN (0,1)),
            assessment_reason TEXT NOT NULL,
            review_status TEXT NOT NULL DEFAULT 'unreviewed'
                CHECK(review_status IN ('unreviewed','reviewed','dismissed')),
            first_seen_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_eitaa_messages_review
            ON eitaa_messages(review_status, first_seen_at DESC);
        """)
        self.db.commit()

    def ingest(self, messages: list[VisibleMessage]) -> dict[str, int]:
        from .store import utc_now
        inserted = 0
        duplicates = 0
        now = utc_now()
        for message in messages:
            if not message.text.strip():
                continue
            if message.message_id.startswith("visible-") or not message.message_id:
                fallback = chr(0).join((
                    message.conversation, message.sender, message.timestamp, message.text
                ))
                stable_id = hashlib.sha256(fallback.encode("utf-8")).hexdigest()
            else:
                stable_id = message.message_id
            key = f"{message.conversation}:{stable_id}"
            assessment = assess_message(message.text)
            cursor = self.db.execute(
                """INSERT OR IGNORE INTO eitaa_messages
                   (message_key,conversation_id,sender,body,received_at,conversation_kind,
                    category,urgency,needs_reply,assessment_reason,first_seen_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (key, message.conversation, message.sender, message.text,
                 message.timestamp, message.kind, assessment.category, assessment.urgency,
                 int(assessment.needs_reply), assessment.reason, now),
            )
            if cursor.rowcount:
                inserted += 1
                self.store._event("eitaa.message_received", key, assessment.category)
            else:
                duplicates += 1
        self.db.commit()
        return {"inserted": inserted, "duplicates": duplicates}

    def list_messages(self, *, review_status: str | None = None,
                      limit: int = 200) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 1000))
        if review_status and review_status not in {"unreviewed", "reviewed", "dismissed"}:
            raise ValueError("وضعیت بازبینی پیام نامعتبر است.")
        if review_status:
            rows = self.db.execute(
                "SELECT * FROM eitaa_messages WHERE review_status=? ORDER BY id DESC LIMIT ?",
                (review_status, limit),
            )
        else:
            rows = self.db.execute(
                "SELECT * FROM eitaa_messages ORDER BY id DESC LIMIT ?", (limit,)
            )
        return [dict(row) for row in rows]

    def mark_reviewed(self, message_id: int, *, dismissed: bool = False) -> None:
        status = "dismissed" if dismissed else "reviewed"
        cursor = self.db.execute(
            "UPDATE eitaa_messages SET review_status=? WHERE id=? AND review_status='unreviewed'",
            (status, int(message_id)),
        )
        if cursor.rowcount != 1:
            raise ValueError("پیام پیدا نشد یا قبلاً بازبینی شده است.")
        self.store._event("eitaa.message_reviewed", str(message_id), status)
        self.db.commit()
