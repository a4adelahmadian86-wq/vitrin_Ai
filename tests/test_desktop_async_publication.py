from types import SimpleNamespace
import hashlib

from vitrin_ai import desktop


def test_approved_eitaayar_send_fails_closed_before_creating_worker(monkeypatch):
    item = {
        "id": "approval-async-1",
        "status": "approved",
        "destination": "eitaayar:channel",
        "message": "متن تأییدشده برای انتشار",
        "attachments": [],
        "payload_sha256": "approved-payload-hash",
    }
    notices = []
    workers = []

    class Cursor:
        def fetchone(self):
            return None

    class Database:
        def execute(self, *args, **kwargs):
            return Cursor()

    class Store:
        db = Database()

        def list_approvals(self):
            return [item]

        def get_setting(self, key, default=""):
            values = {
                "eitaayar_channel_id": "channel",
                "eitaayar_verified_channel": "channel",
                "eitaayar_verification_revision": "1",
                "eitaayar_verified_revision": "",
                "eitaayar_verified_token_sha256": hashlib.sha256(b"local-token").hexdigest(),
            }
            return values.get(key, default)

    class TokenStore:
        path = SimpleNamespace(is_file=lambda: True)
        load = lambda self: "local-token"

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = None
    app.store = Store()
    app.eitaayar_token_store = TokenStore()
    app._publishing_approvals = set()

    monkeypatch.setattr(desktop.threading, "Thread", lambda **kwargs: workers.append(kwargs))
    monkeypatch.setattr(
        desktop.messagebox, "showerror",
        lambda *args, **kwargs: notices.append((args[0], args[1])),
    )

    app._publish_approved_eitaayar(item["id"])

    assert workers == []
    assert app._publishing_approvals == set()
    assert notices and notices[0][0] == "انتشار متوقف شد"
    assert "بررسی اتصال ایتایار" in notices[0][1]


def test_verified_owner_approved_publication_runs_once_in_background(monkeypatch):
    item = {
        "id": "approval-verified",
        "status": "approved",
        "destination": "eitaayar:my_channel",
        "message": "متن نهایی تأییدشده",
        "attachments": [],
        "payload_sha256": "approved-payload-hash",
    }
    events = []
    sends = []
    infos = []
    claims = []

    class Cursor:
        def fetchone(self):
            return None

    class Database:
        def execute(self, *args, **kwargs):
            return Cursor()

        def commit(self):
            pass

    class Store:
        db = Database()

        def list_approvals(self):
            return [item]

        def get_setting(self, key, default=""):
            values = {
                "eitaayar_channel_id": "my_channel",
                "eitaayar_verified_channel": "my_channel",
                "eitaayar_verification_revision": "4",
                "eitaayar_verified_revision": "4",
                "eitaayar_verified_token_sha256": hashlib.sha256(b"local-token").hexdigest(),
            }
            return values.get(key, default)

        def verify_approval_payload(self, approval_id, destination, message, *, attachments):
            return (
                approval_id == item["id"]
                and destination == item["destination"]
                and message == item["message"]
                and attachments == []
            )

        def claim_eitaayar_publication(self, approval_id):
            claims.append(approval_id)
            return True

        def _event(self, event_type, entity_id, detail):
            events.append((event_type, entity_id, detail))

    class TokenStore:
        path = SimpleNamespace(is_file=lambda: True)

        def load(self):
            return "local-token"

    class Operations:
        def list_content_drafts(self):
            return [{
                "id": "draft-verified",
                "channel": "eitaa",
                "body": item["message"],
                "qa_status": "passed",
                "claim_review_required": 0,
            }]

        @staticmethod
        def content_is_ready_for_owner_approval(draft):
            return draft.get("qa_status") == "passed"

        def list_content_assets(self, draft_id):
            return []

        def validate_content_disclosure(self, draft_id):
            return None

        def validate_content_claim_review(self, draft_id):
            return None

    class Status:
        def configure(self, **kwargs):
            self.text = kwargs["text"]

    class Root:
        def after(self, delay, callback):
            callback()

    class ImmediateThread:
        def __init__(self, *, target, daemon):
            self.target = target
        def start(self):
            self.target()

    class FakeReader:
        def fetch(self, username, *, max_pages):
            assert username == "my_channel"
            assert max_pages == 1
            return SimpleNamespace(username=username, posts=[object()])

    class FakeClient:
        @staticmethod
        def validate_chat_id(value):
            return value.lstrip("@")

        def __init__(self, token):
            assert token == "local-token"

        def send_message(self, channel, message):
            sends.append((channel, message))
            return SimpleNamespace(
                message_id=123, chat_id=-100, chat_username=channel, chat_type="public"
            )

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = Root()
    app.store = Store()
    app.operations = Operations()
    app.eitaayar_token_store = TokenStore()
    app.mission_status = Status()
    app._publishing_approvals = set()
    app.refresh = lambda: None

    monkeypatch.setattr(desktop, "PublicEitaaChannelReader", FakeReader)
    monkeypatch.setattr(desktop, "EitaaYarClient", FakeClient)
    monkeypatch.setattr(desktop.threading, "Thread", ImmediateThread)
    monkeypatch.setattr(
        desktop.messagebox, "showinfo",
        lambda *args, **kwargs: infos.append((args, kwargs)),
    )
    monkeypatch.setattr(
        desktop.messagebox, "showerror",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError(args)),
    )

    app._publish_approved_eitaayar(item["id"])

    assert claims == [item["id"]]
    assert sends == [("my_channel", "متن نهایی تأییدشده")]
    assert any(event[0] == "eitaayar.message_sent" for event in events)
    assert app._publishing_approvals == set()
    assert infos and infos[0][0][0] == "پاسخ API ایتایار موفق بود"


def test_immediate_publication_is_blocked_until_public_channel_is_verified(monkeypatch):
    item = {
        "id": "approval-unverified",
        "status": "approved",
        "destination": "eitaayar:channel",
        "message": "متن تأییدشده",
        "attachments": [],
        "payload_sha256": "hash",
    }
    notices = []

    class Cursor:
        def fetchone(self):
            return None

    class Database:
        def execute(self, *args, **kwargs):
            return Cursor()

    class Store:
        db = Database()

        def list_approvals(self):
            return [item]

        def get_setting(self, key, default=""):
            values = {
                "eitaayar_channel_id": "channel",
                "eitaayar_verified_channel": "channel",
                "eitaayar_verification_revision": "1",
                "eitaayar_verified_revision": "1",
                "eitaayar_verified_token_sha256": hashlib.sha256(b"old-token").hexdigest(),
            }
            return values.get(key, default)

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = None
    app.store = Store()
    app.eitaayar_token_store = SimpleNamespace(
        path=SimpleNamespace(is_file=lambda: True),
        load=lambda: "new-token",
    )
    app._publishing_approvals = set()
    monkeypatch.setattr(
        desktop.messagebox, "showerror",
        lambda *args, **kwargs: notices.append(args[0]),
    )

    app._publish_approved_eitaayar(item["id"])

    assert notices == ["انتشار متوقف شد"]
    assert app._publishing_approvals == set()


def test_scheduled_publication_is_blocked_until_public_channel_is_verified():
    failures = []

    class Store:
        def get_setting(self, key, default=""):
            values = {
                "eitaayar_channel_id": "channel",
                "eitaayar_verified_channel": "channel",
                "eitaayar_verification_revision": "1",
                "eitaayar_verified_revision": "1",
                "eitaayar_verified_token_sha256": hashlib.sha256(b"old-token").hexdigest(),
            }
            return values.get(key, default)

    class Operations:
        @staticmethod
        def content_is_ready_for_owner_approval(draft):
            return draft.get("qa_status") == "passed" or (
                draft.get("qa_status") == "needs_review"
                and draft.get("claim_review_required") == 1
            )

        def validate_content_disclosure(self, content_id):
            return None

        def validate_content_claim_review(self, content_id):
            return None

        def get_content_calendar_item(self, schedule_id):
            return {
                "id": schedule_id,
                "status": "planned",
                "publication_state": "ready",
                "owner_approved": 1,
                "destination": "channel",
                "title": "پست زمان‌بندی",
                "qa_status": "passed",
                "claim_review_required": 0,
            }

        def begin_scheduled_publication(self, schedule_id):
            return True

        def fail_scheduled_publication(self, schedule_id, error, *, ambiguous):
            failures.append((schedule_id, error, ambiguous))

    class Status:
        def configure(self, **kwargs):
            pass

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.store = Store()
    app.operations = Operations()
    app.eitaayar_token_store = SimpleNamespace(
        path=SimpleNamespace(is_file=lambda: True),
        load=lambda: "new-token",
    )
    app.mission_status = Status()

    app._dispatch_scheduled_content("schedule-unverified")

    assert len(failures) == 1
    assert failures[0][0] == "schedule-unverified"
    assert failures[0][2] is False
    assert "انتشار زمان‌بندی‌شده متوقف شد" in failures[0][1]


def test_scheduled_publication_is_marked_failed_before_any_worker_or_network(monkeypatch):
    body = "پست زمان‌بندی‌شده"
    item = {
        "id": "schedule-disabled",
        "status": "planned",
        "publication_state": "ready",
        "owner_approved": 1,
        "destination": "channel",
        "title": "پست زمان‌بندی‌شده",
        "qa_status": "passed",
        "claim_review_required": 0,
        "body": body,
        "approved_body_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        "content_id": "draft-1",
        "attachments": [],
    }
    transitions = []
    failures = []
    workers = []

    class Operations:
        def get_content_calendar_item(self, schedule_id):
            return item

        def begin_scheduled_publication(self, schedule_id):
            transitions.append(("begin", schedule_id))
            return True

        def fail_scheduled_publication(self, schedule_id, error, *, ambiguous):
            failures.append((schedule_id, error, ambiguous))

    class Status:
        def configure(self, **kwargs):
            pass

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.operations = Operations()
    app.mission_status = Status()
    app._scheduled_publications_running = set()

    monkeypatch.setattr(desktop.threading, "Thread", lambda **kwargs: workers.append(kwargs))

    app._dispatch_scheduled_content(item["id"])

    assert transitions == [("begin", item["id"])]
    assert len(failures) == 1
    assert failures[0][0] == item["id"]
    assert failures[0][2] is False
    assert "هیچ درخواست شبکه‌ای ارسال نشد" in failures[0][1]
    assert workers == []
from types import SimpleNamespace
import hashlib

from vitrin_ai import desktop
