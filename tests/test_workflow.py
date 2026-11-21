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



def test_stage_registry_exposes_approved_specialist_workflow_metadata(tmp_path: Path):
    store = Store(tmp_path / "db.sqlite3")
    workflow = WorkflowEngine(store)
    stages = {item["stage_id"]: item for item in workflow.list_stages()}

    assert len(stages) == 15
    for index in range(1, 16):
        stage = stages[f"S{index:02}"]
        assert stage["workflow_id"] == f"W-{index:02}"
        assert stage["business_stage_id"] == f"A-{index:02}"
        assert stage["specialist_title"]
        assert stage["acceptance"]
        assert stage["decision"]
        assert stage["owner_gate"]

    assert stages["S08"]["dependencies"] == ["S01", "S05"]
    assert stages["S09"]["dependencies"] == ["S08"]
    assert stages["S10"]["dependencies"] == ["S05", "S09"]
    assert stages["S11"]["dependencies"] == ["S07", "S10"]
    store.close()


def test_reopening_stage_creates_revision_and_resets_downstream_stages(tmp_path: Path):
    store = Store(tmp_path / "db.sqlite3")
    workflow = WorkflowEngine(store)
    workflow.transition("S01", "running")
    workflow.transition("S01", "completed", evidence="W01 v1 accepted")
    workflow.transition("S02", "running")
    workflow.transition("S02", "completed", evidence="W02 evidence v1")
    workflow.transition("S03", "running")

    workflow.reopen_stage("S01", reason="بازنگری در خط مبنا")

    rows = {item["stage_id"]: item for item in workflow.list_stages()}
    assert rows["S01"]["status"] == "not_started"
    assert rows["S01"]["revision"] == 2
    assert rows["S01"]["evidence"] == ""
    assert rows["S02"]["status"] == "not_started"
    assert rows["S02"]["revision"] == 2
    assert rows["S02"]["evidence"] == ""
    assert rows["S03"]["status"] == "not_started"
    assert rows["S03"]["revision"] == 2

    events = store.db.execute(
        "SELECT stage_id,evidence,revision FROM workflow_events WHERE new_status='not_started' ORDER BY id"
    ).fetchall()
    assert any(row["stage_id"] == "S01" and row["evidence"] == "W01 v1 accepted" and row["revision"] == 2 for row in events)
    assert any(row["stage_id"] == "S02" and row["evidence"] == "W02 evidence v1" and row["revision"] == 2 for row in events)
    store.close()


def test_reopening_requires_a_reason_and_valid_stage(tmp_path: Path):
    store = Store(tmp_path / "db.sqlite3")
    workflow = WorkflowEngine(store)
    with pytest.raises(WorkflowError, match="دلیل"):
        workflow.reopen_stage("S01", reason=" ")
    with pytest.raises(WorkflowError, match="شناخته"):
        workflow.reopen_stage("S99", reason="اصلاح")
    store.close()


def test_existing_workflow_database_migrates_revision_columns_without_resetting_status(tmp_path: Path):
    store = Store(tmp_path / "legacy.sqlite3")
    store.db.executescript("""
    CREATE TABLE workflow_stages (
        stage_id TEXT PRIMARY KEY, title TEXT NOT NULL, purpose TEXT NOT NULL,
        output TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'not_started',
        evidence TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '',
        updated_at TEXT NOT NULL
    );
    CREATE TABLE workflow_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT, stage_id TEXT NOT NULL,
        old_status TEXT NOT NULL, new_status TEXT NOT NULL,
        evidence TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    );
    INSERT INTO workflow_stages
    (stage_id,title,purpose,output,status,evidence,reason,updated_at)
    VALUES('S01','old title','old purpose','old output','completed','legacy evidence','','2026-01-01');
    """)
    workflow = WorkflowEngine(store)
    row = next(item for item in workflow.list_stages() if item["stage_id"] == "S01")
    assert row["status"] == "completed"
    assert row["evidence"] == "legacy evidence"
    assert row["revision"] == 1
    event_columns = {r["name"] for r in store.db.execute("PRAGMA table_info(workflow_events)")}
    assert "revision" in event_columns
    store.close()
