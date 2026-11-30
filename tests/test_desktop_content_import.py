import hashlib
from pathlib import Path

import pytest

pytest.importorskip("tkinter")

from vitrin_ai.desktop import VitrinApp
from vitrin_ai.operations import OperationsError


class FakeMissions:
    def __init__(self, mission):
        self.mission = mission

    def get(self, mission_id):
        return self.mission

    def list_research_sources(self, mission_id):
        return []

    def list_research_pages(self, mission_id):
        return []


class FakeOperations:
    def __init__(self):
        self.created = None

    def create_content_draft(self, **kwargs):
        self.created = kwargs
        return "draft-1"


def _app(mission):
    app = object.__new__(VitrinApp)
    app.missions = FakeMissions(mission)
    app.operations = FakeOperations()
    return app


def _delivery(tmp_path, mission, *, with_stages=True):
    aggregate = tmp_path / "aggregate.md"
    aggregate.write_text("گزارش تجمیعی؛ منبع پیش‌نویس قابل انتشار نیست.", encoding="utf-8")
    result = {
        "artifact_path": str(aggregate),
        "artifact_sha256": hashlib.sha256(aggregate.read_bytes()).hexdigest(),
    }
    if with_stages:
        stage_text = (
            "# مرحله نهایی\n\n"
            "[[VITRIN_SELECTED_TOPIC_DRAFT]]\n"
            '{"selected_topic":"موضوع منتخب","title":"عنوان پست",'
            '"body":"عنوان پست\\n\\nمتن آماده انتشار","cta":"اقدام کن",'
            '"hashtags":["#موضوع"],"source_urls":[]}\n'
            "[[/VITRIN_SELECTED_TOPIC_DRAFT]]\n"
        )
        stage = tmp_path / "final-stage.md"
        stage.write_text(stage_text, encoding="utf-8")
        result.update({
            "stage_count": len(mission["plan"]),
            "stages": [
                {"stage": index + 1, "title": title}
                for index, title in enumerate(mission["plan"][:-1])
            ] + [{
                "stage": len(mission["plan"]),
                "title": mission["plan"][-1],
                "artifact_path": str(stage),
                "artifact_sha256": hashlib.sha256(stage.read_bytes()).hexdigest(),
                "quality_gate": {"status": "passed"},
            }],
        })
    return result


def test_channel_draft_import_requires_complete_final_stage_manifest(tmp_path):
    mission = {"scope": "channel_content", "title": "مأموریت", "brief": "", "plan": ["تحقیق", "تولید"]}
    app = _app(mission)
    result = _delivery(tmp_path, mission, with_stages=False)

    with pytest.raises(OperationsError, match="فهرست کامل مراحل"):
        app._save_delivery_to_content_library("mission-1", result)

    assert app.operations.created is None


def test_channel_draft_import_uses_only_hash_verified_final_stage(tmp_path):
    mission = {"scope": "channel_content", "title": "مأموریت", "brief": "", "plan": ["تحقیق", "تولید"]}
    app = _app(mission)
    result = _delivery(tmp_path, mission)

    draft_id = app._save_delivery_to_content_library("mission-1", result)

    assert draft_id == "draft-1"
    assert app.operations.created["title"] == "عنوان پست"
    assert app.operations.created["body"].startswith("عنوان پست")
    assert app.operations.created["sources"] == ["mission://mission-1"]




def test_channel_draft_import_fails_closed_when_research_evidence_cannot_be_read(tmp_path):
    mission = {"scope": "channel_content", "title": "مأموریت", "brief": "", "plan": ["تحقیق", "تولید"]}
    app = _app(mission)

    def unavailable(_mission_id):
        raise OSError("database read failed")

    app.missions.list_research_sources = unavailable
    result = _delivery(tmp_path, mission)
    with pytest.raises(OperationsError, match="خواندن شواهد تحقیق ثبت‌شده ناموفق بود"):
        app._save_delivery_to_content_library("mission-1", result)
    assert app.operations.created is None




def test_channel_draft_import_accepts_inline_url_from_captured_research(tmp_path):
    mission = {"scope": "channel_content", "title": "مأموریت", "brief": "", "plan": ["تحقیق", "تولید"]}
    app = _app(mission)
    app.missions.list_research_sources = lambda _mission_id: [{"url": "https://source.example/report"}]
    result = _delivery(tmp_path, mission)
    stage = Path(result["stages"][-1]["artifact_path"])
    payload = stage.read_text(encoding="utf-8")
    payload = payload.replace("متن آماده انتشار", "متن آماده انتشار؛ منبع: https://source.example/report")
    stage.write_text(payload, encoding="utf-8")
    result["stages"][-1]["artifact_sha256"] = hashlib.sha256(stage.read_bytes()).hexdigest()

    assert app._save_delivery_to_content_library("mission-1", result) == "draft-1"
    assert "https://source.example/report" in app.operations.created["sources"]



def test_channel_draft_import_rejects_unverified_url_embedded_in_body(tmp_path):
    mission = {"scope": "channel_content", "title": "مأموریت", "brief": "", "plan": ["تحقیق", "تولید"]}
    app = _app(mission)
    result = _delivery(tmp_path, mission)
    stage = Path(result["stages"][-1]["artifact_path"])
    payload = stage.read_text(encoding="utf-8")
    payload = payload.replace("متن آماده انتشار", "متن آماده انتشار؛ منبع: https://invented.example/fake")
    stage.write_text(payload, encoding="utf-8")
    result["stages"][-1]["artifact_sha256"] = hashlib.sha256(stage.read_bytes()).hexdigest()

    with pytest.raises(OperationsError, match="نشانی اینترنتی خارج از شواهد"):
        app._save_delivery_to_content_library("mission-1", result)

    assert app.operations.created is None



def test_channel_draft_import_rejects_tampered_final_stage(tmp_path):
    mission = {"scope": "channel_content", "title": "مأموریت", "brief": "", "plan": ["تحقیق", "تولید"]}
    app = _app(mission)
    result = _delivery(tmp_path, mission)
    Path(result["stages"][-1]["artifact_path"]).write_text("tampered", encoding="utf-8")

    with pytest.raises(OperationsError, match="تمامیت خروجی مرحله نهایی"):
        app._save_delivery_to_content_library("mission-1", result)

    assert app.operations.created is None


def test_channel_draft_import_rejects_reordered_stage_manifest(tmp_path):
    mission = {"scope": "channel_content", "title": "مأموریت", "brief": "", "plan": ["تحقیق", "تولید"]}
    app = _app(mission)
    result = _delivery(tmp_path, mission)
    result["stages"][0]["title"] = "مرحله نامرتبط"

    with pytest.raises(OperationsError, match="فهرست کامل مراحل"):
        app._save_delivery_to_content_library("mission-1", result)

    assert app.operations.created is None


def test_desktop_media_call_sites_use_supported_keyword_arguments():
    import ast
    import inspect
    from vitrin_ai.eitaayar import EitaaYarClient

    source = inspect.getsource(VitrinApp)
    tree = ast.parse(source)

    checks = {
        "_open_local_file": inspect.signature(VitrinApp._open_local_file),
        "send_file": inspect.signature(EitaaYarClient.send_file),
    }
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        signature = checks.get(node.func.attr)
        if signature is None:
            continue
        allowed = {
            name for name, parameter in signature.parameters.items()
            if parameter.kind in {
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.KEYWORD_ONLY,
            }
        }
        unsupported = {keyword.arg for keyword in node.keywords if keyword.arg} - allowed
        assert not unsupported, f"{node.func.attr} has unsupported keywords: {sorted(unsupported)}"


def test_approved_channel_publication_resolves_exact_linked_snapshot():
    from types import SimpleNamespace

    digest = "a" * 64
    class Cursor:
        def fetchone(self):
            return {"detail": f"draft-1:{digest}"}

    class Database:
        def execute(self, _sql, params):
            assert params == ("approval-1",)
            return Cursor()

    app = object.__new__(VitrinApp)
    app.store = SimpleNamespace(db=Database())
    snapshot = {"sha256": digest, "draft": {"qa_status": "passed"}, "assets": []}
    app.operations = SimpleNamespace(
        content_publication_snapshot=lambda content_id: snapshot if content_id == "draft-1" else None
    )
    assert app._approved_content_snapshot_for_publication("approval-1") is snapshot


def test_approved_channel_publication_rejects_changed_snapshot_and_missing_link():
    from types import SimpleNamespace
    from vitrin_ai.eitaayar import EitaaYarError

    class Cursor:
        def __init__(self, detail): self.detail = detail
        def fetchone(self): return {"detail": self.detail} if self.detail else None

    class Database:
        def __init__(self, detail): self.detail = detail
        def execute(self, _sql, _params): return Cursor(self.detail)

    app = object.__new__(VitrinApp)
    app.store = SimpleNamespace(db=Database(f"draft-1:{'a' * 64}"))
    app.operations = SimpleNamespace(
        content_publication_snapshot=lambda _content_id: {
            "sha256": "b" * 64, "draft": {"qa_status": "passed"}, "assets": []
        }
    )
    with pytest.raises(EitaaYarError, match="پس از درخواست تأیید تغییر کرده‌اند"):
        app._approved_content_snapshot_for_publication("approval-1")

    app.store.db = Database(None)
    with pytest.raises(EitaaYarError, match="به نسخه مشخصی"):
        app._approved_content_snapshot_for_publication("approval-2")


