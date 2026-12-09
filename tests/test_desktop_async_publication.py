from types import SimpleNamespace
import hashlib

from vitrin_ai import desktop


def test_approved_eitaayar_send_runs_in_background_and_is_one_shot(monkeypatch):
    item = {
        "id": "approval-async-1",
        "status": "approved",
        "destination": "eitaayar:channel",
        "message": "متن تأییدشده برای انتشار",
        "attachments": [],
        "payload_sha256": "approved-payload-hash",
    }
    events = []
    sends = []
    threads = []
    notices = []
    status_updates = []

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
                "eitaayar_channel_id": "channel",
                "eitaayar_verified_channel": "channel",
                "eitaayar_verification_revision": "1",
                "eitaayar_verified_revision": "1",
                "eitaayar_verified_token_sha256": hashlib.sha256(b"local-token").hexdigest(),
            }
            return values.get(key, default)

        def verify_approval_payload(self, *args, **kwargs):
            return True

        def _event(self, event_type, entity_id, detail):
            events.append((event_type, entity_id, detail))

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

        def list_content_drafts(self):
            return [{
                "id": "draft-1", "channel": "eitaa", "body": item["message"],
                "qa_status": "passed", "claim_review_required": 0,
            }]

        def list_content_assets(self, content_id):
            return []

        def verify_content_asset(self, asset):
            return True

    class FakeClient:
        def __init__(self, token):
            assert token == "local-token"

        @staticmethod
        def validate_chat_id(value):
            return value.strip().lstrip("@")

        def send_message(self, chat_id, text):
            sends.append((chat_id, text))
            return SimpleNamespace(message_id=7, chat_id=9, chat_username=chat_id, chat_type="public")

    class DeferredThread:
        def __init__(self, *, target, daemon):
            self.target = target
            self.daemon = daemon

        def start(self):
            threads.append(self)

    class Root:
        def after(self, delay, callback):
            callback()

    class Status:
        def configure(self, **kwargs):
            status_updates.append(kwargs["text"])

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = Root()
    app.store = Store()
    app.operations = Operations()
    app.eitaayar_token_store = SimpleNamespace(
        path=SimpleNamespace(is_file=lambda: True),
        load=lambda: "local-token",
    )
    app._publishing_approvals = set()
    app.mission_status = Status()
    app.refresh = lambda: None

    monkeypatch.setattr(desktop, "EitaaYarClient", FakeClient)
    monkeypatch.setattr(desktop.threading, "Thread", DeferredThread)
    monkeypatch.setattr(
        desktop.messagebox, "showinfo",
        lambda *args, **kwargs: notices.append(("info", args[0])),
    )
    monkeypatch.setattr(
        desktop.messagebox, "showerror",
        lambda *args, **kwargs: notices.append(("error", args[0])),
    )
    monkeypatch.setattr(
        desktop.messagebox, "showwarning",
        lambda *args, **kwargs: notices.append(("warning", args[0])),
    )

    app._publish_approved_eitaayar(item["id"])

    assert sends == []
    assert len(threads) == 1
    assert app._publishing_approvals == {item["id"]}
    assert [event[0] for event in events] == ["eitaayar.send_started"]

    threads[0].target()

    assert sends == [("channel", item["message"])]
    assert [event[0] for event in events] == [
        "eitaayar.send_started", "eitaayar.message_sent"
    ]
    assert app._publishing_approvals == set()
    assert notices == [("info", "پاسخ API ایتایار موفق بود")]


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
    assert "آزمون بدون ارسال" in failures[0][1]


def test_scheduled_publication_worker_start_failure_is_marked_ambiguous(monkeypatch):
    import hashlib

    from types import SimpleNamespace

    body = "پست زمان‌بندی‌شده"
    item = {
        "id": "schedule-worker-start-failure",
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
    status_updates = []

    class Store:
        def get_setting(self, key, default=""):
            values = {
                "eitaayar_channel_id": "channel",
                "eitaayar_verified_channel": "channel",
                "eitaayar_verification_revision": "1",
                "eitaayar_verified_revision": "1",
                "eitaayar_verified_token_sha256": hashlib.sha256(b"local-token").hexdigest(),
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
            return item

        def list_content_assets(self, content_id):
            return []

        def verify_content_asset(self, asset):
            return True

        def begin_scheduled_publication(self, schedule_id):
            transitions.append(("begin", schedule_id))
            return True

        def fail_scheduled_publication(self, schedule_id, error, *, ambiguous):
            failures.append((schedule_id, error, ambiguous))

    class FakeClient:
        @staticmethod
        def validate_chat_id(value):
            return value

    class BrokenThread:
        def __init__(self, *, target, daemon):
            self.target = target
            self.daemon = daemon

        def start(self):
            raise RuntimeError("thread scheduler unavailable")

    class Status:
        def configure(self, **kwargs):
            status_updates.append(kwargs["text"])

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.store = Store()
    app.operations = Operations()
    app.eitaayar_token_store = SimpleNamespace(
        path=SimpleNamespace(is_file=lambda: True),
        load=lambda: "local-token",
    )
    app._scheduled_publications_running = set()
    app.mission_status = Status()

    monkeypatch.setattr(desktop, "EitaaYarClient", FakeClient)
    monkeypatch.setattr(desktop.threading, "Thread", BrokenThread)

    app._dispatch_scheduled_content(item["id"])

    assert transitions == [("begin", item["id"])]
    assert len(failures) == 1
    assert failures[0][0] == item["id"]
    assert failures[0][2] is True
    assert "thread scheduler unavailable" in failures[0][1]
    assert app._scheduled_publications_running == set()
    assert status_updates and "بررسی دستی" in status_updates[-1]
