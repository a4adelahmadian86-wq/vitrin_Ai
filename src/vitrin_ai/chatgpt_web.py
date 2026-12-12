"""Owner-authorized, visible ChatGPT Web handoff through the controlled Firefox profile.

This module never reads cookies, browser storage, passwords or hidden account data.
It interacts only with the visible ChatGPT page in the owner's selected Firefox
profile, submits the prepared mission prompt after the owner enables one-time
consent in Vitrin, and returns only the new assistant response for that mission.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

from .browser import AI_WEB_PROVIDERS, DEFAULT_AI_PROVIDER, FirefoxProfile
from .eitaa import EitaaConnectionError, MarionetteClient


class ChatGPTWebError(RuntimeError):
    """A safe, user-facing error in the visible ChatGPT Web workflow."""


class ChatGPTPageUnsupported(ChatGPTWebError):
    """The visible ChatGPT page does not expose a supported composer."""


class ChatGPTSubmissionNotAttempted(ChatGPTPageUnsupported):
    """A failure known to have occurred before the send command was issued."""


class ChatGPTLoginRequired(ChatGPTSubmissionNotAttempted):
    """The owner must sign in to ChatGPT in the visible Firefox window."""


class ChatGPTResponseTimeout(ChatGPTWebError):
    """ChatGPT did not finish the response within the bounded wait."""


CHATGPT_STATE_SCRIPT = r"""
return (() => {
  const visible = el => {
    if (!el) return false;
    const rect = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    return rect.width > 0 && rect.height > 0 &&
      style.display !== 'none' && style.visibility !== 'hidden';
  };
  const selectors = [
    '#prompt-textarea',
    '[data-testid="prompt-textarea"]',
    'textarea[placeholder*="Message"]',
    'textarea[placeholder*="پیام"]',
    '[contenteditable="true"][data-placeholder]',
    '[contenteditable="true"][role="textbox"]'
  ];
  const composer = selectors.map(s => document.querySelector(s)).find(visible);
  const authText = [...document.querySelectorAll('a,button')].filter(visible)
    .map(el => (el.innerText || el.getAttribute('aria-label') || '').trim())
    .join(' ');
  const loginPath = /\/(auth|login|sign-in)(\/|$)/i.test(location.pathname);
  const loginHost = location.hostname === 'auth.openai.com';
  const loginRequired = !composer && (
    loginHost || loginPath || !!document.querySelector('input[type="password"]') ||
    /(log in|sign up|ورود|ثبت.?نام)/i.test(authText)
  );
  const assistants = [...document.querySelectorAll('[data-message-author-role="assistant"]')];
  const users = [...document.querySelectorAll('[data-message-author-role="user"]')];
  return {
    url: location.href,
    ready: document.readyState,
    composer_found: !!composer,
    login_required: !!loginRequired,
    assistant_count: assistants.length,
    user_count: users.length
  };
})();
"""

FILL_PROMPT_SCRIPT = r"""
return (() => {
  const text = arguments[0];
  if (typeof text !== 'string' || !text.trim()) return {ok: false, reason: 'empty'};
  const visible = el => {
    if (!el) return false;
    const rect = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    return rect.width > 0 && rect.height > 0 &&
      style.display !== 'none' && style.visibility !== 'hidden';
  };
  const selectors = [
    '#prompt-textarea',
    '[data-testid="prompt-textarea"]',
    'textarea[placeholder*="Message"]',
    'textarea[placeholder*="پیام"]',
    '[contenteditable="true"][data-placeholder]',
    '[contenteditable="true"][role="textbox"]'
  ];
  const el = selectors.map(s => document.querySelector(s)).find(visible);
  if (!el || el.disabled || el.getAttribute('aria-disabled') === 'true') {
    return {ok: false, reason: 'composer-unavailable'};
  }
  el.focus();
  if (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') {
    const proto = el.tagName === 'TEXTAREA'
      ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
    if (!setter) return {ok: false, reason: 'value-setter-unavailable'};
    setter.call(el, text);
    el.dispatchEvent(new InputEvent('input', {
      bubbles: true, inputType: 'insertText', data: text
    }));
    el.dispatchEvent(new Event('change', {bubbles: true}));
    return {ok: el.value === text, length: el.value.length};
  }
  const selection = window.getSelection();
  const range = document.createRange();
  range.selectNodeContents(el);
  range.deleteContents();
  range.collapse(true);
  selection.removeAllRanges();
  selection.addRange(range);
  let inserted = false;
  try { inserted = document.execCommand('insertText', false, text); } catch (_) {}
  if (!inserted) return {ok: false, reason: 'contenteditable-insert-failed'};
  const finalText = el.innerText || el.textContent || '';
  return {ok: finalText === text, length: finalText.length};
})();
"""

SEND_PROMPT_SCRIPT = r"""
return (() => {
  const expected = arguments[0];
  if (typeof expected !== 'string' || !expected.trim()) {
    return {sent: false, reason: 'missing-expected-prompt'};
  }
  const visible = el => {
    if (!el) return false;
    const rect = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    return rect.width > 0 && rect.height > 0 &&
      style.display !== 'none' && style.visibility !== 'hidden';
  };
  const selectors = [
    '#prompt-textarea',
    '[data-testid="prompt-textarea"]',
    'textarea[placeholder*="Message"]',
    'textarea[placeholder*="پیام"]',
    '[contenteditable="true"][data-placeholder]',
    '[contenteditable="true"][role="textbox"]'
  ];
  const composer = selectors.map(s => document.querySelector(s)).find(visible);
  if (!composer) return {sent: false, reason: 'composer-not-visible'};
  const current = composer.tagName === 'TEXTAREA' || composer.tagName === 'INPUT'
    ? composer.value : (composer.innerText || composer.textContent || '');
  if (current !== expected) {
    return {sent: false, reason: 'composer-text-mismatch'};
  }
  const buttons = [...document.querySelectorAll('button')];
  const send = buttons.find(button => {
    if (button.disabled || button.getAttribute('aria-disabled') === 'true') return false;
    const rect = button.getBoundingClientRect();
    const style = getComputedStyle(button);
    if (rect.width <= 0 || rect.height <= 0 ||
        style.display === 'none' || style.visibility === 'hidden') return false;
    const label = [
      button.getAttribute('aria-label') || '',
      button.getAttribute('data-testid') || '',
      button.getAttribute('title') || ''
    ].join(' ');
    return /send-button|send prompt|send message|ارسال/i.test(label);
  });
  if (!send) return {sent: false, reason: 'send-button-not-found'};
  send.click();
  return {sent: true};
})();
"""

USER_MESSAGE_STATE_SCRIPT = r"""
return (() => {
  const messages = [...document.querySelectorAll('[data-message-author-role="user"]')];
  const last = messages.length ? messages[messages.length - 1] : null;
  return {
    count: messages.length,
    text: last ? (last.innerText || last.textContent || '').trim().slice(0, 250000) : ''
  };
})();
"""

STOP_GENERATION_SCRIPT = r"""
return (() => {
  const button = [...document.querySelectorAll('button')].find(el => {
    const label = [
      el.getAttribute('aria-label') || '',
      el.getAttribute('data-testid') || '',
      el.getAttribute('title') || ''
    ].join(' ');
    const rect = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    return /stop-button|stop generating|توقف/i.test(label) &&
      !el.disabled && rect.width > 0 && rect.height > 0 &&
      style.display !== 'none' && style.visibility !== 'hidden';
  });
  if (!button) return {stopped: false};
  button.click();
  return {stopped: true};
})();
"""

RESPONSE_STATE_SCRIPT = r"""
return (() => {
  const baseline = Number(arguments[0] || 0);
  const messages = [...document.querySelectorAll('[data-message-author-role="assistant"]')];
  const fresh = messages.slice(Math.min(baseline, messages.length));
  const text = fresh.map(el => (el.innerText || el.textContent || '').trim())
    .filter(Boolean).join('\n\n').slice(0, 250000);
  const stop = [...document.querySelectorAll('button')].some(button => {
    const label = [
      button.getAttribute('aria-label') || '',
      button.getAttribute('data-testid') || '',
      button.getAttribute('title') || ''
    ].join(' ');
    const rect = button.getBoundingClientRect();
    const style = getComputedStyle(button);
    return /stop-button|stop generating|توقف/i.test(label) &&
      !button.disabled && rect.width > 0 && rect.height > 0 &&
      style.display !== 'none' && style.visibility !== 'hidden';
  });
  return {count: messages.length, text, generating: stop};
})();
"""


class ChatGPTWebAutomation:
    """Control the visible ChatGPT page using the owner's persistent Firefox profile."""

    def __init__(
        self,
        browser: FirefoxProfile,
        *,
        client_factory=None,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ):
        self.browser = browser
        self.client_factory = client_factory or MarionetteClient
        self.sleep = sleep
        self.monotonic = monotonic
        self.url = AI_WEB_PROVIDERS[DEFAULT_AI_PROVIDER]["url"]

    @staticmethod
    def _validate_origin(url: str) -> None:
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or parsed.hostname not in {"chatgpt.com", "chat.openai.com", "auth.openai.com"}
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port not in {None, 443}
        ):
            raise ChatGPTWebError(
                "صفحه فعال، دامنه رسمی ChatGPT نیست؛ برای جلوگیری از ارسال متن، عملیات متوقف شد."
            )

    @classmethod
    def _assert_current_origin(cls, client) -> None:
        url = str(client.execute_script("return window.location.href;") or "")
        cls._validate_origin(url)

    def _connect(self, *, timeout: float = 30.0):
        deadline = self.monotonic() + timeout
        last_error = None
        while self.monotonic() < deadline:
            client = self.client_factory(timeout=2.0)
            try:
                client.connect()
                client.start_session()
                reported = client.profile_path
                expected = getattr(self.browser, "profile_dir", None)
                if not reported or expected is None:
                    raise ChatGPTWebError(
                        "هویت نمایه Firefox قابل تأیید نیست؛ ارسال متن مسدود شد."
                    )
                actual_path = os.path.normcase(str(Path(reported).resolve()))
                expected_path = os.path.normcase(str(Path(expected).resolve()))
                if actual_path != expected_path:
                    raise ChatGPTWebError(
                        "نشست Firefox متعلق به نمایه انتخاب‌شده ویترین نیست؛ ارسال متن مسدود شد."
                    )
                url = str(client.execute_script("return window.location.href;") or "")
                self._validate_origin(url)
                state = client.execute_script(CHATGPT_STATE_SCRIPT)
                if not isinstance(state, dict):
                    last_error = ChatGPTPageUnsupported(
                        "وضعیت صفحه ChatGPT ساختار قابل‌خواندن ندارد."
                    )
                elif state.get("composer_found") or state.get("login_required"):
                    return client, state
                else:
                    last_error = ChatGPTPageUnsupported(
                        "صفحه ChatGPT بارگذاری شد، اما کادر گفت‌وگوی پشتیبانی‌شده پیدا نشد."
                    )
            except ChatGPTWebError:
                client.end_session()
                raise
            except (EitaaConnectionError, OSError, ValueError, TypeError) as exc:
                last_error = exc
            client.end_session()
            self.sleep(0.5)
        raise ChatGPTWebError(
            "اتصال کنترل‌شده به صفحه ChatGPT برقرار نشد. "
            + (str(last_error) if last_error else "مهلت آماده‌سازی پایان یافت.")
        ) from last_error

    def inspect_session(self) -> dict:
        if not self.browser.open(self.url):
            raise ChatGPTWebError(
                self.browser.last_error or "صفحه ChatGPT در Firefox باز نشد."
            )
        client, state = self._connect()
        try:
            if state.get("login_required"):
                raise ChatGPTLoginRequired(
                    "ورود به ChatGPT لازم است. در Firefox وارد حساب خودت شو و آزمون را دوباره اجرا کن."
                )
            if not state.get("composer_found"):
                raise ChatGPTPageUnsupported(
                    "کادر گفت‌وگوی ChatGPT پیدا نشد؛ ساختار صفحه ممکن است تغییر کرده باشد."
                )
            return {
                "status": "ready",
                "assistant_count": int(state.get("assistant_count") or 0),
                "url": state.get("url", self.url),
            }
        finally:
            client.end_session()

    def run(
        self,
        prompt: str,
        *,
        cancel_event=None,
        progress_callback: Callable[[str], None] | None = None,
        timeout: float = 600.0,
        poll_interval: float = 2.0,
    ) -> str:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ChatGPTSubmissionNotAttempted("متن مأموریت برای ارسال خالی است.")
        if cancel_event is not None and cancel_event.is_set():
            raise ChatGPTSubmissionNotAttempted("اجرای خودکار ChatGPT پیش از بازکردن مرورگر لغو شد.")
        if not self.browser.open(self.url):
            raise ChatGPTSubmissionNotAttempted(
                self.browser.last_error or "صفحه ChatGPT در Firefox باز نشد؛ هیچ متنی ارسال نشد."
            )
        try:
            client, state = self._connect()
        except ChatGPTSubmissionNotAttempted:
            raise
        except ChatGPTWebError as exc:
            raise ChatGPTSubmissionNotAttempted(
                f"اتصال به صفحه ChatGPT پیش از ارسال ناموفق بود؛ هیچ متنی ارسال نشد. {exc}"
            ) from exc
        try:
            if state.get("login_required"):
                raise ChatGPTLoginRequired(
                    "ورود به ChatGPT لازم است. در پنجره Firefox وارد حساب خودت شو؛ "
                    "سپس در ویترین دوباره «شروع» را بزن."
                )
            if not state.get("composer_found"):
                raise ChatGPTSubmissionNotAttempted(
                    "کادر گفت‌وگوی ChatGPT پیدا نشد؛ هیچ متنی ارسال نشد."
                )
            baseline = int(state.get("assistant_count") or 0)
            if cancel_event is not None and cancel_event.is_set():
                raise ChatGPTSubmissionNotAttempted(
                    "اجرای خودکار ChatGPT پیش از واردکردن متن لغو شد."
                )
            try:
                self._assert_current_origin(client)
                filled = client.execute_script(FILL_PROMPT_SCRIPT, [prompt])
            except (ChatGPTWebError, EitaaConnectionError, OSError, ValueError, TypeError) as exc:
                raise ChatGPTSubmissionNotAttempted(
                    "آماده‌سازی کادر ChatGPT پیش از ارسال ناموفق بود؛ هیچ متنی ارسال نشد."
                ) from exc
            if not isinstance(filled, dict) or filled.get("ok") is not True:
                raise ChatGPTSubmissionNotAttempted(
                    "ویترین نتوانست متن را با اطمینان در کادر ChatGPT قرار دهد؛ هیچ ارسالی انجام نشد."
                )
            if cancel_event is not None and cancel_event.is_set():
                raise ChatGPTSubmissionNotAttempted(
                    "اجرای خودکار ChatGPT پس از آماده‌سازی متن و پیش از ارسال لغو شد."
                )
            try:
                sent = client.execute_script(SEND_PROMPT_SCRIPT, [prompt])
            except Exception as exc:
                # The click may have reached the page even if Marionette lost its
                # response. Keep the one-shot marker and require manual inspection.
                raise ChatGPTWebError(
                    "نتیجه فرمان ارسال به ChatGPT نامشخص است؛ پیش از هر ارسال مجدد، "
                    "گفت‌وگوی باز را بررسی کن."
                ) from exc
            if not isinstance(sent, dict) or sent.get("sent") is not True:
                raise ChatGPTSubmissionNotAttempted(
                    "دکمه ارسال ChatGPT پیدا نشد یا آماده نبود؛ متن ارسال نشد و در حافظه موقت باقی ماند."
                )
            if progress_callback:
                progress_callback("در حال تأیید ثبت دقیق پیام در گفت‌وگوی ChatGPT…")
            self._wait_for_prompt_submission(
                client,
                prompt,
                baseline=int(state.get("user_count") or 0),
                cancel_event=cancel_event,
                timeout=15.0,
                poll_interval=0.25,
            )
            if progress_callback:
                progress_callback("ثبت دقیق پرامپت تأیید شد؛ منتظر تکمیل پاسخ هستیم…")
            return self._wait_for_response(
                client,
                baseline,
                cancel_event=cancel_event,
                progress_callback=progress_callback,
                timeout=timeout,
                poll_interval=poll_interval,
            )
        finally:
            client.end_session()

    @staticmethod
    def _normalize_message_text(value: str) -> str:
        return " ".join(str(value or "").split())

    def _wait_for_prompt_submission(
        self,
        client,
        prompt: str,
        *,
        baseline: int,
        cancel_event=None,
        timeout: float,
        poll_interval: float,
    ) -> None:
        """Require the exact submitted user message to appear before importing a reply."""
        expected = self._normalize_message_text(prompt)
        deadline = self.monotonic() + timeout
        while self.monotonic() < deadline:
            if cancel_event is not None and cancel_event.is_set():
                try:
                    client.execute_script(STOP_GENERATION_SCRIPT)
                except (EitaaConnectionError, OSError, ValueError):
                    pass
                raise ChatGPTWebError("اجرای خودکار ChatGPT پس از ارسال به درخواست مالک متوقف شد.")
            try:
                self._assert_current_origin(client)
                state = client.execute_script(USER_MESSAGE_STATE_SCRIPT)
            except (EitaaConnectionError, OSError, ValueError) as exc:
                raise ChatGPTWebError(
                    "پس از فشردن ارسال، ثبت پیام در صفحه ChatGPT قابل بررسی نبود؛ پاسخ وارد ویترین نشد."
                ) from exc
            if isinstance(state, dict):
                count = int(state.get("count") or 0)
                if count > baseline:
                    actual = self._normalize_message_text(state.get("text") or "")
                    if actual != expected:
                        raise ChatGPTPageUnsupported(
                            "پیام ثبت‌شده در ChatGPT با پرامپت مأموریت یکسان نیست؛ "
                            "برای جلوگیری از واردکردن پاسخ نامرتبط، مأموریت متوقف شد."
                        )
                    return
            self.sleep(max(0.1, poll_interval))
        raise ChatGPTPageUnsupported(
            "پس از فشردن ارسال، پیام دقیق مأموریت در گفت‌وگوی ChatGPT تأیید نشد؛ "
            "هیچ پاسخی وارد ویترین نمی‌شود و پرامپت برای مسیر دستی در دسترس می‌ماند."
        )

    def _wait_for_response(
        self,
        client,
        baseline: int,
        *,
        cancel_event=None,
        progress_callback=None,
        timeout: float,
        poll_interval: float,
    ) -> str:
        deadline = self.monotonic() + timeout
        previous_text = ""
        stable_polls = 0
        last_progress = 0.0
        while self.monotonic() < deadline:
            if cancel_event is not None and cancel_event.is_set():
                try:
                    client.execute_script(STOP_GENERATION_SCRIPT)
                except (EitaaConnectionError, OSError, ValueError):
                    pass
                raise ChatGPTWebError("اجرای خودکار ChatGPT به درخواست مالک متوقف شد.")
            try:
                self._assert_current_origin(client)
                state = client.execute_script(RESPONSE_STATE_SCRIPT, [baseline])
            except (EitaaConnectionError, OSError) as exc:
                raise ChatGPTWebError(
                    "ارتباط Firefox هنگام دریافت پاسخ قطع شد؛ وضعیت ارسال را در صفحه ChatGPT بررسی کن."
                ) from exc
            if not isinstance(state, dict):
                raise ChatGPTWebError("پاسخ صفحه ChatGPT ساختار قابل‌خواندن ندارد.")
            text = str(state.get("text") or "").strip()
            generating = bool(state.get("generating"))
            if int(state.get("count") or 0) > baseline and text:
                if text == previous_text and not generating:
                    stable_polls += 1
                else:
                    stable_polls = 0
                previous_text = text
                if stable_polls >= 3:
                    return text
            if progress_callback and self.monotonic() - last_progress >= 10.0:
                progress_callback("ChatGPT هنوز در حال تولید پاسخ است؛ ویترین منتظر می‌ماند…")
                last_progress = self.monotonic()
            self.sleep(max(0.1, poll_interval))
        raise ChatGPTResponseTimeout(
            "مهلت دریافت پاسخ ChatGPT پایان یافت. مأموریت حذف نشده است؛ "
            "اگر پاسخ در Firefox کامل شده، آن را در ویترین ثبت کن."
        )
