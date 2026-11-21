from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]


def test_d1_migration_creates_core_tables():
    sql = (ROOT / "migrations" / "0001_init.sql").read_text(encoding="utf-8")
    connection = sqlite3.connect(":memory:")
    connection.executescript(sql)
    names = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    assert {"tasks", "chat_messages", "approval_requests", "audit_events", "content_items", "leads"} <= names


def test_task_status_constraint_is_enforced():
    sql = (ROOT / "migrations" / "0001_init.sql").read_text(encoding="utf-8")
    connection = sqlite3.connect(":memory:")
    connection.executescript(sql)
    try:
        connection.execute(
            "INSERT INTO tasks(id,title,status,created_at,updated_at) VALUES('x','bad','unknown','now','now')"
        )
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("Invalid task status was accepted")


def test_owner_ui_contains_required_sections():
    html = (ROOT / "public" / "index.html").read_text(encoding="utf-8")
    required = [
        'data-view="home"',
        'data-view="assistant"',
        'data-view="tasks"',
        'data-view="content"',
        'data-view="customers"',
        'data-view="orders"',
        'data-view="products"',
        'data-view="approvals"',
        'data-view="reports"',
        'data-view="settings"',
    ]
    for marker in required:
        assert marker in html


def test_worker_has_no_outbound_send_endpoint():
    worker = (ROOT / "src" / "worker.js").read_text(encoding="utf-8")
    assert '"/api/send"' not in worker
    assert "external_sending:false" in worker
    assert "accessAuthorized(request,env)" in worker


def test_business_workflow_has_fifteen_native_stages():
    base = (ROOT / "migrations" / "0001_init.sql").read_text(encoding="utf-8")
    workflow = (ROOT / "migrations" / "0002_business_workflow.sql").read_text(encoding="utf-8")
    connection = sqlite3.connect(":memory:")
    connection.executescript(base)
    connection.executescript(workflow)
    rows = connection.execute(
        "SELECT stage_id, status FROM business_stages ORDER BY stage_order"
    ).fetchall()
    assert len(rows) == 15
    assert rows[0] == ("S01", "ready")
    assert rows[-1][0] == "S15"


def test_prompt_library_is_not_runtime_engine():
    worker = (ROOT / "src" / "worker.js").read_text(encoding="utf-8")
    workflow = (ROOT / "docs" / "BUSINESS_WORKFLOW.md").read_text(encoding="utf-8")
    assert "/api/prompts" not in worker
    assert "not an execution-prompt library" in workflow
    assert '"/api/workflow"' in worker


def test_pwa_manifest_and_cloud_config_are_valid_json():
    import json

    manifest = json.loads((ROOT / "public" / "manifest.webmanifest").read_text(encoding="utf-8"))
    config = json.loads((ROOT / "wrangler.jsonc").read_text(encoding="utf-8"))
    assert manifest["dir"] == "rtl"
    assert manifest["display"] == "standalone"
    assert manifest["icons"]
    assert config["assets"]["binding"] == "ASSETS"
    assert config["ai"]["binding"] == "AI"
    assert config["d1_databases"][0]["binding"] == "DB"
    assert config["vars"]["AI_MODEL"].endswith("-fast")

def test_task_creation_api_is_owner_authenticated_and_audited():
    worker = (ROOT / "src" / "worker.js").read_text(encoding="utf-8")
    assert 'request.method==="POST"&&url.pathname==="/api/tasks"' in worker
    assert "task.created" in worker
    assert "accessAuthorized(request,env)" in worker

def test_exact_approval_payload_migration_adds_required_fields():
    base = (ROOT / "migrations" / "0001_init.sql").read_text(encoding="utf-8")
    workflow = (ROOT / "migrations" / "0002_business_workflow.sql").read_text(encoding="utf-8")
    approval = (ROOT / "migrations" / "0003_exact_approval_payload.sql").read_text(encoding="utf-8")
    connection = sqlite3.connect(":memory:")
    connection.executescript(base)
    connection.executescript(workflow)
    connection.executescript(approval)
    columns = {row[1] for row in connection.execute("PRAGMA table_info(approval_requests)")}
    assert {"message_text", "attachments_json", "payload_json", "approved_hash"} <= columns


def test_approval_api_binds_exact_payload_and_never_sends():
    worker = (ROOT / "src" / "worker.js").read_text(encoding="utf-8")
    ui = (ROOT / "public" / "app.js").read_text(encoding="utf-8")
    assert "sha256Hex" in worker
    assert "approved_hash=payload_hash" in worker
    assert 'decision==="edit"' in worker
    assert 'decision==="approve"' in worker
    assert "sent:false" in worker
    assert 'data-approval-action="approve"' in ui
    assert 'data-approval-action="reject"' in ui
    assert 'data-approval-action="edit"' in ui
