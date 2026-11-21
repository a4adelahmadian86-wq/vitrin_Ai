from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Stage:
    id: str
    title: str
    purpose: str
    output: str
    dependencies: tuple[str, ...] = ()


STAGES: tuple[Stage, ...] = (
    Stage("S01", "خط مبنا و محدوده", "تثبیت مأموریت، محدودیت‌ها، واقعیت‌ها و معیارهای موفقیت", "نسخه مبنای کسب‌وکار"),
    Stage("S02", "تحقیق بازار", "جمع‌آوری شواهد تاریخ‌دار از بازار ایران، رقبا، نیازها و نشانه‌های پرداخت", "دفتر شواهد و گزارش بازار", ("S01",)),
    Stage("S03", "انتخاب بخش مشتری", "مقایسه گروه‌های مشتری با معیارهای یکسان", "رتبه‌بندی بخش‌های مشتری", ("S02",)),
    Stage("S04", "اعتبارسنجی تقاضا", "سنجش فوریت، تکرار، جایگزین و شواهد تمایل به پرداخت", "گزارش اعتبارسنجی", ("S03",)),
    Stage("S05", "پیشنهاد ارزش", "تعریف پیشنهادهای روشن و متکی به شواهد", "کارت‌های پیشنهاد ارزش", ("S04",)),
    Stage("S06", "طراحی خدمت یا محصول", "تعیین دامنه، ورودی، خروجی، استثنا، هزینه و معیار پذیرش", "مشخصات خدمت/محصول", ("S05",)),
    Stage("S07", "آزمون توان AI", "آزمون حالت عادی، ناقص و مرزی و ثبت محدودیت‌ها", "گزارش آزمون توان", ("S06",)),
    Stage("S08", "هویت برند", "تدوین جایگاه، لحن، هویت و شخصیت برند", "راهنمای برند", ("S01", "S05")),
    Stage("S09", "نظام محتوا", "تحقیق، برنامه‌ریزی، تولید و کنترل کیفیت محتوای مستند", "نظام سردبیری و پیش‌نویس‌ها", ("S08",)),
    Stage("S10", "جذب مخاطب و سرنخ", "ساخت مسیرهای سنجش‌پذیر و غیرهرزنامه‌ای جذب مخاطب و سرنخ", "خط لوله سرنخ و سنجه‌ها", ("S05", "S09")),
    Stage("S11", "ارزیابی سفارش", "سنجش درخواست واقعی با دامنه آزموده، ظرفیت و ریسک", "پرونده سفارش واجد/فاقد شرایط", ("S07", "S10")),
    Stage("S12", "قیمت‌گذاری و پیشنهاد", "محاسبه هزینه و آماده‌سازی دامنه، قیمت و شرایط", "پیشنهاد و پیش‌نویس پیام", ("S11",)),
    Stage("S13", "اجرای پروژه", "اجرای کار آزموده و نگهداری نسخه‌ها و شواهد", "تحویل‌دادنی نسخه‌دار و گزارش اجرا", ("S12",)),
    Stage("S14", "کنترل کیفیت و تحویل", "کنترل معیارهای پذیرش، عیب‌ها و بسته تحویل", "گزارش QA و بسته تحویل", ("S13",)),
    Stage("S15", "تحلیل و بهبود", "اندازه‌گیری مخاطب، سرنخ، تبدیل، درآمد، هزینه و کیفیت", "گزارش KPI و فهرست بهبود", ("S14",)),
)

VALID_STATES = {
    "not_started", "ready", "running", "blocked",
    "needs_owner_decision", "qa_pending", "completed",
    "failed", "superseded",
}


class WorkflowError(ValueError):
    pass


class WorkflowEngine:
    """Deterministic native workflow state and dependency gates."""

    def __init__(self, store):
        self.store = store
        self.db = store.db
        self._schema()
        self._seed()

    def _schema(self) -> None:
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS workflow_stages (
            stage_id TEXT PRIMARY KEY, title TEXT NOT NULL, purpose TEXT NOT NULL,
            output TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'not_started',
            evidence TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS workflow_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, stage_id TEXT NOT NULL,
            old_status TEXT NOT NULL, new_status TEXT NOT NULL,
            evidence TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        """)
        self.db.commit()

    def _seed(self) -> None:
        from .store import utc_now
        for stage in STAGES:
            self.db.execute(
                """INSERT OR IGNORE INTO workflow_stages
                (stage_id,title,purpose,output,status,updated_at)
                VALUES(?,?,?,?,?,?)""",
                (stage.id, stage.title, stage.purpose, stage.output, "not_started", utc_now()),
            )
        self.db.commit()

    def _status(self, stage_id: str) -> str:
        row = self.db.execute(
            "SELECT status FROM workflow_stages WHERE stage_id=?", (stage_id,)
        ).fetchone()
        if row is None:
            raise WorkflowError(f"مرحله {stage_id} شناخته‌شده نیست.")
        return row["status"]

    def list_stages(self) -> list[dict[str, Any]]:
        rows = self.db.execute("SELECT * FROM workflow_stages ORDER BY stage_id").fetchall()
        result = []
        for row in rows:
            item = dict(row)
            stage = next(s for s in STAGES if s.id == item["stage_id"])
            unmet = [dep for dep in stage.dependencies if self._status(dep) != "completed"]
            item["dependencies"] = list(stage.dependencies)
            item["unmet_dependencies"] = unmet
            item["effective_status"] = (
                "blocked" if unmet and item["status"] not in {"completed", "superseded"}
                else ("ready" if item["status"] == "not_started" and not unmet else item["status"])
            )
            result.append(item)
        return result

    def transition(self, stage_id: str, new_status: str, *,
                   evidence: str = "", reason: str = "") -> None:
        from .store import utc_now
        if new_status not in VALID_STATES:
            raise WorkflowError("وضعیت مرحله نامعتبر است.")
        row = self.db.execute(
            "SELECT status FROM workflow_stages WHERE stage_id=?", (stage_id,)
        ).fetchone()
        if row is None:
            raise WorkflowError(f"مرحله {stage_id} شناخته‌شده نیست.")
        old_status = row["status"]
        if old_status in {"completed", "superseded"}:
            raise WorkflowError("مرحله نهایی‌شده قابل تغییر مستقیم نیست؛ ابتدا فرایند بازنگری تعریف شود.")
        stage = next(s for s in STAGES if s.id == stage_id)
        unmet = [dep for dep in stage.dependencies if self._status(dep) != "completed"]
        if new_status == "running" and unmet:
            raise WorkflowError("پیش‌نیازها تکمیل نشده‌اند: " + ", ".join(unmet))
        if new_status == "completed" and old_status not in {"running", "qa_pending"}:
            raise WorkflowError("برای تکمیل، ابتدا مرحله را وارد وضعیت اجرا یا کنترل کیفیت کن.")
        if new_status == "completed" and not evidence.strip():
            raise WorkflowError("تکمیل مرحله بدون ثبت شواهد پذیرش مجاز نیست.")
        if new_status == "completed" and unmet:
            raise WorkflowError("مرحله بدون تکمیل پیش‌نیازها قابل بستن نیست: " + ", ".join(unmet))
        self.db.execute(
            "UPDATE workflow_stages SET status=?,evidence=?,reason=?,updated_at=? WHERE stage_id=?",
            (new_status, evidence.strip(), reason.strip(), utc_now(), stage_id),
        )
        self.db.execute(
            """INSERT INTO workflow_events(stage_id,old_status,new_status,evidence,reason,created_at)
            VALUES(?,?,?,?,?,?)""",
            (stage_id, old_status, new_status, evidence.strip(), reason.strip(), utc_now()),
        )
        self.db.commit()

    def summary(self) -> dict[str, int]:
        rows = self.db.execute(
            "SELECT status,COUNT(*) AS n FROM workflow_stages GROUP BY status"
        ).fetchall()
        result = {state: 0 for state in VALID_STATES}
        result.update({row["status"]: row["n"] for row in rows})
        result["total"] = len(STAGES)
        result["effective_ready"] = sum(
            1 for item in self.list_stages() if item["effective_status"] == "ready"
        )
        return result
