import pytest

from vitrin_ai.chatgpt_web import (
    CHATGPT_STATE_SCRIPT,
    FILL_PROMPT_SCRIPT,
    RESPONSE_STATE_SCRIPT,
    SEND_PROMPT_SCRIPT,
    ChatGPTLoginRequired,
    ChatGPTPageUnsupported,
    ChatGPTWebAutomation,
    ChatGPTWebError,
)


class FakeBrowser:
    def __init__(self, tmp_path, *, opens=True):
        self.profile_dir = tmp_path / "Vitrin-AI"
        self.profile_dir.mkdir()
        self.last_error = ""
        self.opens = opens
        self.opened = []

    def open(self, url):
        self.opened.append(url)
        return self.opens


class FakeClient:
    def __init__(self, *, state=None, responses=None, fill=None, send=None, url="https://chatgpt.com/"):
        self.profile_path = None
        self.expected_profile_path = None
        self.state = state or {
            "url": url,
            "ready": "complete",
            "composer_found": True,
            "login_required": False,
            "assistant_count": 0,
        }
        self.responses = list(responses or [])
        self.fill = fill or {"ok": True}
        self.send = send or {"sent": True}
        self.calls = []
        self.ended = False

    def connect(self):
        self.calls.append(("connect",))

    def start_session(self):
        self.profile_path = self.expected_profile_path

    def execute_script(self, script, args=None):
        self.calls.append(("script", script, args))
        if script == "return window.location.href;":
            return self.state["url"]
        if script == CHATGPT_STATE_SCRIPT:
            return self.state
        if script == FILL_PROMPT_SCRIPT:
            return self.fill
        if script == SEND_PROMPT_SCRIPT:
            return self.send
        if script == RESPONSE_STATE_SCRIPT:
            return self.responses.pop(0) if self.responses else {
                "count": 0, "text": "", "generating": False
            }
        raise AssertionError("Unexpected script")

    def end_session(self):
        self.ended = True


def make_automation(tmp_path, client, *, sleep=lambda seconds: None):
    global browser
    browser = FakeBrowser(tmp_path)
    client.expected_profile_path = str(browser.profile_dir)
    return ChatGPTWebAutomation(
        browser,
        client_factory=lambda timeout: client,
        sleep=sleep,
    )


def test_run_submits_prompt_and_returns_only_new_stable_assistant_response(tmp_path):
    response_states = [
        {"count": 1, "text": "پاسخ ناقص", "generating": True},
        {"count": 1, "text": "پاسخ کامل و نهایی", "generating": False},
        {"count": 1, "text": "پاسخ کامل و نهایی", "generating": False},
        {"count": 1, "text": "پاسخ کامل و نهایی", "generating": False},
    ]
    client = FakeClient(responses=response_states)
    automation = make_automation(tmp_path, client)

    result = automation.run("این متن مأموریت است", timeout=10, poll_interval=0.01)

    assert result == "پاسخ کامل و نهایی"
    assert browser.opened == ["https://chatgpt.com/"]
    fill_call = next(call for call in client.calls if len(call) > 1 and call[1] == FILL_PROMPT_SCRIPT)
    assert fill_call[2] == ["این متن مأموریت است"]
    assert any(len(call) > 1 and call[1] == SEND_PROMPT_SCRIPT for call in client.calls)
    assert client.ended is True


def test_login_required_blocks_prompt_insertion_and_submission(tmp_path):
    client = FakeClient(state={
        "url": "https://chatgpt.com/",
        "ready": "complete",
        "composer_found": False,
        "login_required": True,
        "assistant_count": 0,
    })
    automation = make_automation(tmp_path, client)

    with pytest.raises(ChatGPTLoginRequired):
        automation.run("mission prompt")

    assert not any(len(call) > 1 and call[1] in {FILL_PROMPT_SCRIPT, SEND_PROMPT_SCRIPT} for call in client.calls)
    assert client.ended is True


def test_wrong_origin_blocks_before_reading_or_sending_prompt(tmp_path):
    client = FakeClient(url="https://chatgpt.com.evil.example/")
    automation = make_automation(tmp_path, client)

    with pytest.raises(ChatGPTWebError, match="دامنه رسمی"):
        automation.run("mission prompt")

    assert not any(len(call) > 1 and call[1] in {CHATGPT_STATE_SCRIPT, FILL_PROMPT_SCRIPT, SEND_PROMPT_SCRIPT} for call in client.calls)
    assert client.ended is True


def test_unsupported_composer_fails_closed_without_sending(tmp_path):
    client = FakeClient(fill={"ok": False, "reason": "composer-unavailable"})
    automation = make_automation(tmp_path, client)

    with pytest.raises(ChatGPTPageUnsupported, match="هیچ ارسالی انجام نشد"):
        automation.run("mission prompt")

    assert not any(len(call) > 1 and call[1] == SEND_PROMPT_SCRIPT for call in client.calls)
    assert client.ended is True


def test_missing_send_button_does_not_claim_prompt_was_sent(tmp_path):
    client = FakeClient(send={"sent": False, "reason": "send-button-not-found"})
    automation = make_automation(tmp_path, client)

    with pytest.raises(ChatGPTPageUnsupported, match="متن ارسال نشد"):
        automation.run("mission prompt")

    assert client.ended is True


def test_inspect_session_reports_logged_in_composer_without_sending(tmp_path):
    client = FakeClient()
    automation = make_automation(tmp_path, client)

    state = automation.inspect_session()

    assert state["status"] == "ready"
    assert state["assistant_count"] == 0
    assert not any(len(call) > 1 and call[1] in {FILL_PROMPT_SCRIPT, SEND_PROMPT_SCRIPT} for call in client.calls)
    assert client.ended is True


def test_open_failure_is_reported_without_creating_browser_session(tmp_path):
    browser = FakeBrowser(tmp_path, opens=False)
    browser.last_error = "Firefox unavailable"
    automation = ChatGPTWebAutomation(browser, client_factory=lambda timeout: pytest.fail("must not connect"))

    with pytest.raises(ChatGPTWebError, match="Firefox unavailable"):
        automation.run("mission prompt")
