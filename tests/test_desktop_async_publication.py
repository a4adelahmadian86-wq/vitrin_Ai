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
                "eitaayar_verified_revision": "1",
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
    assert "انتشار ایتایار فعلاً غیرفعال است" in notices[0][1]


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
    assert "انتشار ایتایار فعلاً غیرفعال است" in failures[0][1]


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
                "eitaayar_verified_revision": "1",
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
    assert "انتشار ایتایار فعلاً غیرفعال است" in notices[0][1]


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
    assert "انتشار ایتایار فعلاً غیرفعال است" in failures[0][1]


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
