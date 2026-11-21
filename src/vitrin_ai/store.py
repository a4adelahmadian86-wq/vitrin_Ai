from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def payload_hash(destination: str, message: str, attachments: list[str] | None = None) -> str:
    canonical = json.dumps(
        {"destination": destination.strip(), "message": message,
         "attachments": attachments or []},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class Store:
    """Persistent local state. The database is deliberately outside the repository."""

    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self._schema()

    def _schema(self) -> None:
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, details TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'queued', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS approvals (
            id TEXT PRIMARY KEY, destination TEXT NOT NULL, message TEXT NOT NULL,
            attachments_json TEXT NOT NULL DEFAULT '[]', payload_sha256 TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL,
            decided_at TEXT, decision_note TEXT
        );
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, event_type TEXT NOT NULL,
            entity_id TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
        );
        """)
        self.db.commit()

    def add_task(self, title: str, details: str = "") -> str:
        task_id = str(uuid.uuid4())
        self.db.execute(
            "INSERT INTO tasks(id,title,details,created_at) VALUES(?,?,?,?)",
            (task_id, title.strip(), details.strip(), utc_now()),
        )
        self._event("task.created", task_id, title.strip())
        self.db.commit()
        return task_id

    def list_tasks(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM tasks ORDER BY CASE status WHEN 'active' THEN 0 WHEN 'queued' THEN 1 ELSE 2 END, created_at DESC"
        )]

    def add_approval(self, destination: str, message: str,
                     attachments: list[str] | None = None) -> str:
        if not destination.strip() or not message.strip():
            raise ValueError("مقصد و متن پیام نباید خالی باشند.")
        approval_id = str(uuid.uuid4())
        files = attachments or []
        digest = payload_hash(destination, message, files)
        self.db.execute(
            """INSERT INTO approvals(id,destination,message,attachments_json,
               payload_sha256,created_at) VALUES(?,?,?,?,?,?)""",
            (approval_id, destination.strip(), message, json.dumps(files, ensure_ascii=False),
             digest, utc_now()),
        )
        self._event("approval.created", approval_id, digest)
        self.db.commit()
        return approval_id

    def list_approvals(self, status: str | None = None) -> list[dict[str, Any]]:
        if status:
            rows = self.db.execute(
                "SELECT * FROM approvals WHERE status=? ORDER BY created_at", (status,)
            )
        else:
            rows = self.db.execute("SELECT * FROM approvals ORDER BY created_at DESC")
        result = []
        for row in rows:
            item = dict(row)
            item["attachments"] = json.loads(item.pop("attachments_json"))
            result.append(item)
        return result

    def decide_approval(self, approval_id: str, decision: str, note: str = "") -> None:
        if decision not in {"approved", "rejected"}:
            raise ValueError("تصمیم نامعتبر است.")
        row = self.db.execute("SELECT * FROM approvals WHERE id=?", (approval_id,)).fetchone()
        if row is None or row["status"] != "pending":
            raise ValueError("درخواست دیگر در وضعیت انتظار نیست.")
        self.db.execute(
            "UPDATE approvals SET status=?,decided_at=?,decision_note=? WHERE id=? AND status='pending'",
            (decision, utc_now(), note, approval_id),
        )
        self._event(f"approval.{decision}", approval_id, row["payload_sha256"])
        self.db.commit()

    def edit_approval(self, approval_id: str, destination: str, message: str,
                      attachments: list[str] | None = None) -> str:
        row = self.db.execute("SELECT status FROM approvals WHERE id=?", (approval_id,)).fetchone()
        if row is None or row["status"] != "pending":
            raise ValueError("فقط درخواست در انتظار قابل ویرایش است.")
        # Editing never preserves the old approval: cancel it and create a new request.
        self.db.execute(
            "UPDATE approvals SET status='superseded',decided_at=?,decision_note='ویرایش و ایجاد درخواست جدید' WHERE id=?",
            (utc_now(), approval_id),
        )
        self.db.commit()
        return self.add_approval(destination, message, attachments)

    def _event(self, event_type: str, entity_id: str, detail: str = "") -> None:
        self.db.execute(
            "INSERT INTO events(event_type,entity_id,detail,created_at) VALUES(?,?,?,?)",
            (event_type, entity_id, detail, utc_now()),
        )

    def close(self) -> None:
        self.db.close()
