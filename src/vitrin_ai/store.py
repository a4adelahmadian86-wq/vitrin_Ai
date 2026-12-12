from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def attachment_manifest(paths: list[str] | None = None) -> list[dict[str, Any]]:
    """Hash attachment bytes at approval creation; paths alone are never approval evidence."""
    manifest = []
    for raw_path in paths or []:
        try:
            path = Path(raw_path).expanduser().resolve(strict=True)
        except OSError as exc:
            raise ValueError(f"پیوست پیدا نشد یا قابل خواندن نیست: {raw_path}") from exc
        if not path.is_file():
            raise ValueError(f"پیوست باید فایل باشد: {path.name}")
        digest = hashlib.sha256()
        size = 0
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
                size += len(chunk)
        manifest.append({
            "name": path.name,
            "path": str(path),
            "size": size,
            "sha256": digest.hexdigest(),
        })
    return manifest


def payload_hash(destination: str, message: str,
                 attachments: list[dict[str, Any]] | None = None) -> str:
    canonical = json.dumps(
        {"destination": destination.strip(), "message": message,
         "attachments": attachments or []},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class DatabaseIntegrityError(RuntimeError):
    """Raised when an existing local Vitrin database fails integrity/schema checks."""


class Store:
    """Persistent local state. The database is deliberately outside the repository."""

    REQUIRED_TABLES = {"tasks", "approvals", "events", "settings"}

    @staticmethod
    def inspect_database(path: Path, require_full_schema: bool = False) -> tuple[bool, str]:
        path = Path(path)
        if not path.exists() or path.stat().st_size == 0:
            return True, "new database"
        connection = None
        try:
            connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
            checks = [row[0] for row in connection.execute("PRAGMA integrity_check")]
            if checks != ["ok"]:
                return False, "; ".join(str(item) for item in checks)
            tables = {
                row[0] for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            required = Store.REQUIRED_TABLES if require_full_schema else {"tasks"}
            missing = required - tables
            if missing:
                return False, "missing tables: " + ", ".join(sorted(missing))
            return True, "ok"
        except sqlite3.DatabaseError as exc:
            return False, str(exc)
        finally:
            if connection is not None:
                connection.close()

    @classmethod
    def validate_snapshot_file(cls, source: Path) -> None:
        source = Path(source).expanduser().resolve(strict=True)
        if not source.is_file() or source.stat().st_size == 0:
            raise ValueError("فایل پشتیبان معتبر نیست.")
        valid, detail = cls.inspect_database(source, require_full_schema=True)
        if not valid:
            raise ValueError(f"سلامت فایل پشتیبان تأیید نشد: {detail}")

    @classmethod
    def recover_from_snapshot(cls, path: Path, source: Path) -> tuple["Store", Path]:
        """Preserve a corrupt DB and sidecars, then restore only from a verified snapshot."""
        path = Path(path).expanduser().resolve()
        source = Path(source).expanduser().resolve(strict=True)
        cls.validate_snapshot_file(source)
        valid, detail = cls.inspect_database(path)
        if valid or not path.is_file():
            raise ValueError("پایگاه داده مقصد خراب یا نیازمند بازیابی تشخیص داده نشد.")

        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        preserved = path.with_name(f"{path.name}.corrupt-{stamp}")
        shutil.copy2(path, preserved)
        sidecars: dict[str, Path] = {}
        for suffix in ("-wal", "-shm"):
            original = Path(str(path) + suffix)
            if original.exists():
                saved = Path(str(preserved) + suffix)
                shutil.copy2(original, saved)
                sidecars[suffix] = saved

        path.unlink()
        for suffix in sidecars:
            Path(str(path) + suffix).unlink(missing_ok=True)

        store = None
        try:
            store = cls(path)
            store.restore_snapshot(source)
            store._event(
                "database.crash_recovered", str(source),
                f"preserved_corrupt_database={preserved}; integrity={detail}",
            )
            store.db.commit()
            return store, preserved
        except Exception:
            if store is not None:
                store.close()
            path.unlink(missing_ok=True)
            for suffix in ("-wal", "-shm"):
                Path(str(path) + suffix).unlink(missing_ok=True)
            shutil.copy2(preserved, path)
            for suffix, saved in sidecars.items():
                shutil.copy2(saved, Path(str(path) + suffix))
            raise

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists() and self.path.stat().st_size:
            valid, detail = self.inspect_database(self.path)
            if not valid:
                raise DatabaseIntegrityError(
                    f"پایگاه داده ویترین سالم نیست: {detail}. "
                    "برای بازیابی باید یک نسخه پشتیبان سالم انتخاب شود."
                )
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self._schema()

    def _schema(self) -> None:
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, details TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'queued', created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT '', completed_at TEXT,
            result TEXT NOT NULL DEFAULT '', blocked_reason TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS approvals (
            id TEXT PRIMARY KEY, destination TEXT NOT NULL, message TEXT NOT NULL,
            attachments_json TEXT NOT NULL DEFAULT '[]', payload_sha256 TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL,
            decided_at TEXT, decision_note TEXT
        );
        CREATE TABLE IF NOT EXISTS eitaayar_send_claims (
            approval_id TEXT PRIMARY KEY,
            payload_sha256 TEXT NOT NULL,
            claimed_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, event_type TEXT NOT NULL,
            entity_id TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        """)
        # Add lifecycle fields to existing local task databases without losing records.
        task_columns = {row["name"] for row in self.db.execute("PRAGMA table_info(tasks)")}
        for name, definition in (
            ("updated_at", "TEXT NOT NULL DEFAULT ''"),
            ("completed_at", "TEXT"),
            ("result", "TEXT NOT NULL DEFAULT ''"),
            ("blocked_reason", "TEXT NOT NULL DEFAULT ''"),
        ):
            if name not in task_columns:
                self.db.execute(f"ALTER TABLE tasks ADD COLUMN {name} {definition}")
        self.db.execute("UPDATE tasks SET updated_at=created_at WHERE updated_at=''")
        self.db.commit()

    def get_setting(self, key: str, default: str = "") -> str:
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        if not key or len(key) > 100:
            raise ValueError("شناسه تنظیم نامعتبر است.")
        self.db.execute(
            """INSERT INTO settings(key,value,updated_at) VALUES(?,?,?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at""",
            (key, value, utc_now()),
        )
        self._event("setting.updated", key, value)
        self.db.commit()

    def add_task(self, title: str, details: str = "") -> str:
        if not title.strip():
            raise ValueError("عنوان کار نباید خالی باشد.")
        task_id = str(uuid.uuid4())
        now = utc_now()
        self.db.execute(
            "INSERT INTO tasks(id,title,details,created_at,updated_at) VALUES(?,?,?,?,?)",
            (task_id, title.strip(), details.strip(), now, now),
        )
        self._event("task.created", task_id, title.strip())
        self.db.commit()
        return task_id

    def update_task_status(self, task_id: str, status: str, *, note: str = "") -> None:
        """Apply an audited manual task transition; completion/block/reopen require evidence."""
        allowed = {"queued", "active", "blocked", "done", "cancelled"}
        if status not in allowed:
            raise ValueError("وضعیت کار نامعتبر است.")
        row = self.db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise ValueError("کار موردنظر پیدا نشد.")
        old = row["status"]
        if old == status:
            raise ValueError("کار از قبل همین وضعیت را دارد.")
        transitions = {
            "queued": {"active", "blocked", "cancelled"},
            "active": {"queued", "blocked", "done", "cancelled"},
            "blocked": {"queued", "cancelled"},
            "done": {"queued"},
            "cancelled": {"queued"},
        }
        if status not in transitions.get(old, set()):
            raise ValueError("تغییر وضعیت درخواستی مجاز نیست.")
        note = note.strip()
        if status in {"done", "blocked", "cancelled"} and not note:
            raise ValueError("برای تکمیل، مسدود یا لغو کردن کار باید نتیجه/دلیل ثبت شود.")
        if old in {"done", "cancelled", "blocked"} and status == "queued" and not note:
            raise ValueError("برای بازگشایی کار باید دلیل ثبت شود.")
        now = utc_now()
        completed_at = now if status == "done" else None
        result = note if status == "done" else ("" if status == "queued" else row["result"])
        blocked_reason = note if status == "blocked" else ("" if status != "blocked" else row["blocked_reason"])
        self.db.execute(
            """UPDATE tasks SET status=?,updated_at=?,completed_at=?,result=?,blocked_reason=?
               WHERE id=?""",
            (status, now, completed_at, result, blocked_reason, task_id),
        )
        self._event(
            "task.status_changed", task_id,
            json.dumps({"from": old, "to": status, "note": note}, ensure_ascii=False, sort_keys=True),
        )
        self.db.commit()

    def list_tasks(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.db.execute(
            """SELECT * FROM tasks
               ORDER BY CASE status WHEN 'active' THEN 0 WHEN 'queued' THEN 1
                    WHEN 'blocked' THEN 2 WHEN 'done' THEN 3 ELSE 4 END,
                    updated_at DESC"""
        )]

    def add_approval(self, destination: str, message: str,
                     attachments: list[str] | None = None) -> str:
        if not destination.strip() or not message.strip():
            raise ValueError("مقصد و متن پیام نباید خالی باشند.")
        approval_id = str(uuid.uuid4())
        manifest = attachment_manifest(attachments)
        digest = payload_hash(destination, message, manifest)
        self.db.execute(
            """INSERT INTO approvals(id,destination,message,attachments_json,
               payload_sha256,created_at) VALUES(?,?,?,?,?,?)""",
            (approval_id, destination.strip(), message,
             json.dumps(manifest, ensure_ascii=False, sort_keys=True), digest, utc_now()),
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

    def verify_approval_payload(self, approval_id: str, destination: str,
                                message: str, attachments: list[str] | None = None) -> bool:
        row = self.db.execute(
            "SELECT payload_sha256,status FROM approvals WHERE id=?", (approval_id,)
        ).fetchone()
        if row is None or row["status"] != "approved":
            return False
        manifest = attachment_manifest(attachments)
        return row["payload_sha256"] == payload_hash(destination, message, manifest)

    def decide_approval(self, approval_id: str, decision: str, note: str = "") -> None:
        """Atomically transition one pending approval and append its audit event."""
        if decision not in {"approved", "rejected"}:
            raise ValueError("تصمیم نامعتبر است.")
        try:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(
                "SELECT payload_sha256 FROM approvals WHERE id=? AND status='pending'",
                (approval_id,),
            ).fetchone()
            if row is None:
                self.db.rollback()
                raise ValueError("درخواست دیگر در وضعیت انتظار نیست.")
            cursor = self.db.execute(
                "UPDATE approvals SET status=?,decided_at=?,decision_note=? "
                "WHERE id=? AND status='pending'",
                (decision, utc_now(), note, approval_id),
            )
            if cursor.rowcount != 1:
                self.db.rollback()
                raise ValueError("درخواست دیگر در وضعیت انتظار نیست.")
            self._event(f"approval.{decision}", approval_id, row["payload_sha256"])
            self.db.commit()
        except Exception:
            if self.db.in_transaction:
                self.db.rollback()
            raise

    def claim_eitaayar_publication(self, approval_id: str) -> bool:
        """Durably claim a single outbound attempt for an approved payload.

        SQLite's write lock plus the primary-key constraint makes this safe
        across independent Store connections and application processes.
        Historical send markers are also honored for pre-migration databases.
        """
        try:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(
                "SELECT status,payload_sha256 FROM approvals WHERE id=?",
                (approval_id,),
            ).fetchone()
            if row is None or row["status"] != "approved":
                self.db.rollback()
                raise ValueError("فقط درخواست تأییدشده قابل رزرو برای انتشار است.")
            prior = self.db.execute(
                "SELECT 1 FROM events WHERE entity_id=? AND event_type IN "
                "('eitaayar.send_started','eitaayar.message_sent') LIMIT 1",
                (approval_id,),
            ).fetchone()
            if prior:
                self.db.rollback()
                return False
            try:
                self.db.execute(
                    "INSERT INTO eitaayar_send_claims(approval_id,payload_sha256,claimed_at) "
                    "VALUES(?,?,?)",
                    (approval_id, row["payload_sha256"], utc_now()),
                )
            except sqlite3.IntegrityError:
                self.db.rollback()
                return False
            self._event("eitaayar.send_started", approval_id, row["payload_sha256"])
            self.db.commit()
            return True
        except sqlite3.Error as exc:
            if self.db.in_transaction:
                self.db.rollback()
            raise RuntimeError(
                "رزرو یک‌باره انتشار در پایگاه داده انجام نشد؛ برای جلوگیری از ارسال تکراری، انتشار متوقف شد."
            ) from exc
        except Exception:
            if self.db.in_transaction:
                self.db.rollback()
            raise

    def edit_approval(self, approval_id: str, destination: str, message: str,
                      attachments: list[str] | None = None) -> str:
        row = self.db.execute("SELECT status FROM approvals WHERE id=?", (approval_id,)).fetchone()
        if row is None or row["status"] != "pending":
            raise ValueError("فقط درخواست در انتظار قابل ویرایش است.")
        # Validate and create the replacement first; failed edits must not erase the old request.
        new_id = self.add_approval(destination, message, attachments)
        self.db.execute(
            "UPDATE approvals SET status='superseded',decided_at=?,decision_note='ویرایش و ایجاد درخواست جدید' WHERE id=? AND status='pending'",
            (utc_now(), approval_id),
        )
        self._event("approval.superseded", approval_id, new_id)
        self.db.commit()
        return new_id

    def _event(self, event_type: str, entity_id: str, detail: str = "") -> None:
        self.db.execute(
            "INSERT INTO events(event_type,entity_id,detail,created_at) VALUES(?,?,?,?)",
            (event_type, entity_id, detail, utc_now()),
        )

    def backup_snapshot(self, backup_dir: Path, keep: int = 20) -> Path:
        """Create and verify a consistent SQLite snapshot, then retain recent copies."""
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        target = backup_dir / f"vitrin-{stamp}.sqlite3"
        temporary = target.with_suffix(".tmp")
        destination = sqlite3.connect(temporary)
        try:
            self.db.backup(destination)
            destination.commit()
        finally:
            destination.close()
        check = sqlite3.connect(temporary)
        try:
            result = check.execute("PRAGMA integrity_check").fetchone()[0]
            if result != "ok":
                raise RuntimeError(f"نسخه پشتیبان سالم نیست: {result}")
        finally:
            check.close()
        os.replace(temporary, target)
        backups = sorted(backup_dir.glob("vitrin-*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in backups[keep:]:
            try:
                old.unlink()
            except OSError:
                pass
        return target

    def restore_snapshot(self, source: Path) -> None:
        """Restore a verified Vitrin snapshot into the open database connection.

        The source is opened read-only and checked before any destination changes.
        SQLite's backup API handles WAL databases safely.
        """
        source = Path(source).expanduser().resolve(strict=True)
        if not source.is_file():
            raise ValueError("فایل پشتیبان معتبر نیست.")
        incoming = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True)
        try:
            integrity = incoming.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise ValueError("سلامت فایل پشتیبان تأیید نشد.")
            tables = {
                row[0] for row in incoming.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            required = {"tasks", "approvals", "events", "settings"}
            if not required.issubset(tables):
                raise ValueError("این فایل، پشتیبان معتبر پایگاه داده ویترین نیست.")
            incoming.backup(self.db)
            self.db.commit()
        finally:
            incoming.close()
        self._schema()
        self._event("database.restored", str(source), "verified SQLite snapshot")
        self.db.commit()

    def close(self) -> None:
        self.db.close()
