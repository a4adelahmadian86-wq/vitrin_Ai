from pathlib import Path

import pytest

from vitrin_ai.store import Store
from vitrin_ai.workflow import WorkflowEngine, WorkflowError, STAGES


def test_workflow_seeds_all_fifteen_native_stages(tmp_path: Path):
    store = Store(tmp_path / "db.sqlite3")
    workflow = WorkflowEngine(store)
    assert len(workflow.list_stages()) == 15
    assert workflow.summary()["total"] == 15
    store.close()


def test_stage_cannot_run_before_dependencies_complete(tmp_path: Path):
    store = Store(tmp_path / "db.sqlite3")
    workflow = WorkflowEngine(store)
    with pytest.raises(WorkflowError, match="پیش‌نیاز"):
        workflow.transition("S02", "running")
    store.close()


def test_stage_requires_acceptance_evidence_to_complete(tmp_path: Path):
    store = Store(tmp_path / "db.sqlite3")
    workflow = WorkflowEngine(store)
    with pytest.raises(WorkflowError, match="اجرا"):
        workflow.transition("S01", "completed", evidence="بدون اجرا")
    workflow.transition("S01", "running")
    with pytest.raises(WorkflowError, match="شواهد"):
        workflow.transition("S01", "completed")
    workflow.transition("S01", "completed", evidence="نسخه مبنا ثبت شد؛ ارجاع W01 v1.0")
    assert workflow.list_stages()[1]["effective_status"] == "ready"
    store.close()


def test_stage_transition_is_audited_and_persistent(tmp_path: Path):
    path = tmp_path / "db.sqlite3"
    store = Store(path)
    workflow = WorkflowEngine(store)
    workflow.transition("S01", "running", reason="آغاز تثبیت")
    workflow.transition("S01", "completed", evidence="مبنای ثبت‌شده")
    events = store.db.execute("SELECT COUNT(*) FROM workflow_events").fetchone()[0]
    assert events == 2
    store.close()
    reopened = Store(path)
    workflow2 = WorkflowEngine(reopened)
    assert workflow2.list_stages()[0]["status"] == "completed"
    reopened.close()


def test_completed_stage_is_immutable_without_revision_flow(tmp_path: Path):
    store = Store(tmp_path / "db.sqlite3")
    workflow = WorkflowEngine(store)
    workflow.transition("S01", "running")
    workflow.transition("S01", "completed", evidence="evidence")
    with pytest.raises(WorkflowError, match="نهایی"):
        workflow.transition("S01", "running")
    store.close()


def test_stage_registry_ids_match_business_workflow():
    assert [s.id for s in STAGES] == [f"S{i:02}" for i in range(1, 16)]
