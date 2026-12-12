from types import SimpleNamespace
import hashlib

from vitrin_ai import desktop


def test_approved_eitaayar_send_fails_closed_before_database_or_network(monkeypatch):
    notices = []
    workers = []

    class Store:
        def list_approvals(self):
            raise AssertionError("disabled publication must not inspect approvals")

    app = desktop.VitrinApp.__new__(desktop.VitrinApp)
    app.root = None
    app.store = Store()
    app._publishing_approvals = set()
    monkeypatch.setattr(
        desktop.messagebox, "showerror",
        lambda *args, **kwargs: notices.append(args),
    )
    monkeypatch.setattr(
        desktop.threading, "Thread",
        lambda **kwargs: workers.append(kwargs),
    )

    app._publish_approved_eitaayar("approval-disabled")

    assert desktop.EitaaYarClient.OUTBOUND_PUBLICATION_ENABLED is False
    assert workers == []
    assert app._publishing_approvals == set()
    assert notices and notices[0][0] == "انتشار ایتایار غیرفعال است"
    assert "هیچ درخواست ارسال به شبکه فرستاده نمی‌شود" in notices[0][1]


def test_scheduled_publication_is_disabled_even_after_diagnostic_verification():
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
    assert "هیچ درخواست شبکه‌ای ارسال نشد" in failures[0][1]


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
