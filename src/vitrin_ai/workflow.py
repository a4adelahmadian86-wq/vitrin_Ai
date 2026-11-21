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


# Approved specialist-workflow metadata. This enriches the state registry;
# it does not claim that autonomous execution or semantic QA is implemented.
SPECIALIST_DETAILS: dict[str, dict[str, str]] = {
    "S01": {"workflow_id":"W-01","business_stage_id":"A-01","specialist_title":"تثبیت محدوده و خط مبنا","acceptance":"تصمیم‌های صریح حفظ؛ تعارض و مجهول آشکار؛ مرز ویترین و فراست روشن.","decision":"تثبیت محدوده یا ثبت فرضیه برای مجهولات.","owner_gate":"تصویب خط مبنا در موارد نیازمند تصمیم مالک."},
    "S02": {"workflow_id":"W-02","business_stage_id":"A-02","specialist_title":"کشف بازار و رقبا","acceptance":"ادعاهای مهم دارای منبع و تاریخ؛ داده ایران از جهانی جدا؛ علاقه با تمایل به پرداخت اشتباه نشود.","decision":"کفایت شواهد مسئله برای ادامه تحقیق.","owner_gate":"تماس/پیام تحقیقاتی بیرونی فقط با تأیید دقیق مقصد و متن."},
    "S03": {"workflow_id":"W-03","business_stage_id":"A-03","specialist_title":"انتخاب مشتری آغازین","acceptance":"یک یا دو بخش مسئله‌محور با درد، دسترسی، فوریت و قابلیت پرداخت روشن.","decision":"انتخاب بخش مشتری آغازین.","owner_gate":"تصویب بخش آغازین توسط مالک."},
    "S04": {"workflow_id":"W-04","business_stage_id":"A-04","specialist_title":"اعتبارسنجی مسئله و تقاضا","acceptance":"پرسش بی‌طرف؛ تفکیک رفتار از اظهار علاقه؛ نمونه کوچک نماینده کل بازار فرض نشود.","decision":"ادامه به S05 یا بازگشت به S02/S03.","owner_gate":"تماس/نظرسنجی بیرونی فقط با تأیید دقیق پیام و مقصد."},
    "S05": {"workflow_id":"W-05","business_stage_id":"A-05","specialist_title":"پیشنهاد ارزش","acceptance":"مشتری، مسئله، نتیجه، محدودیت و مدرک اثبات روشن؛ بدون وعده تضمینی.","decision":"انتخاب پیشنهاد ارزش قابل آزمون.","owner_gate":"تصویب گزینه پیشنهادی توسط مالک."},
    "S06": {"workflow_id":"W-06","business_stage_id":"A-06","specialist_title":"طراحی خدمت/محصول","acceptance":"ورودی، خروجی، دامنه، استثنا، هزینه و معیار پذیرش قابل آزمون.","decision":"محدود و قابل تحویل بودن دامنه.","owner_gate":"تصویب دامنه و محدودیت خدمت."},
    "S07": {"workflow_id":"W-07","business_stage_id":"A-07","specialist_title":"آزمون توان، کیفیت و اقتصاد","acceptance":"معیارهای حیاتی پاس؛ خطای بحرانی صفر؛ هزینه و محدودیت معلوم؛ بازبینی مستقل در موارد حساس.","decision":"قبولی، اصلاح و آزمون مجدد، یا حذف خدمت؛ شکست یعنی عدم عرضه.","owner_gate":"تصویب معیار آزمون و تصمیم عرضه؛ خودارزیابی AI مستقل نیست."},
    "S08": {"workflow_id":"W-08","business_stage_id":"A-08","specialist_title":"جایگاه، هویت و کاراکتر برند","acceptance":"جایگاه، لحن، هویت بصری و ثبات کاراکتر روشن؛ مرز ویترین/فراست حفظ شود.","decision":"انتخاب مسیر هویت سازگار با شواهد و مرجع برند.","owner_gate":"تصمیم مالک درباره نقش لوگوها و هویت منتخب."},
    "S09": {"workflow_id":"W-09","business_stage_id":"A-09","specialist_title":"نظام تحریریه و صحت محتوا","acceptance":"منبع و تاریخ، صحت، فایده، لحن، حقوق محتوا و برچسب نمونه فرضی کنترل شود.","decision":"آمادگی پیش‌نویس برای انتشار.","owner_gate":"انتشار در ایتا پیام بیرونی است و به تأیید دقیق مقصد/متن/پیوست نیاز دارد."},
    "S10": {"workflow_id":"W-10","business_stage_id":"A-10","specialist_title":"جذب و ثبت سرنخ","acceptance":"هر سرنخ منبع، نیاز و وضعیت داشته باشد؛ رشد سنجش‌پذیر و غیرهرزنامه‌ای.","decision":"ادامه کانال/آزمایش بر پایه هزینه و کیفیت.","owner_gate":"پیام دعوت یا تبلیغ بیرونی در ایتا فقط با تأیید دقیق مالک."},
    "S11": {"workflow_id":"W-11","business_stage_id":"A-11","specialist_title":"تشخیص و ارزیابی سفارش","acceptance":"دامنه و توان روشن؛ سفارش خارج از توان آزموده یا نامطمئن رد؛ ابهام حیاتی حل‌نشده یعنی عدم پذیرش.","decision":"آماده‌سازی پیشنهاد، سؤال تکمیلی یا رد محترمانه.","owner_gate":"پیام سؤال/رد به مشتری در ایتا نیازمند تأیید دقیق مقصد و متن."},
    "S12": {"workflow_id":"W-12","business_stage_id":"A-12","specialist_title":"پیشنهاد و قیمت‌گذاری","acceptance":"دامنه، مبلغ، موعد، فرض‌ها، استثناها و هزینه کل روشن و قابل دفاع.","decision":"اقتصادی و قابل تحویل بودن پیشنهاد.","owner_gate":"ارسال قیمت/پیشنهاد از ایتا فقط پس از تأیید همان پیام؛ اقدام مالی خارج از دامنه."},
    "S13": {"workflow_id":"W-13","business_stage_id":"A-13","specialist_title":"اجرای پروژه و کنترل تغییر","acceptance":"فقط سفارش مصوب و روش آزموده؛ ثبت نسخه، تغییر دامنه و خطا.","decision":"ادامه در محدوده یا توقف و بازبرآورد.","owner_gate":"پیام/تعهد جدید به مشتری در ایتا نیازمند تأیید؛ اقدام مالی خودکار ممنوع."},
    "S14": {"workflow_id":"W-14","business_stage_id":"A-14","specialist_title":"کنترل کیفیت و تحویل","acceptance":"معیارهای حیاتی پاس؛ نقص مسدودکننده صفر؛ نسخه تحویل و شواهد آزمون مشخص.","decision":"قبولی، بازگشت به S13 برای اصلاح، یا توقف امن.","owner_gate":"پیام تحویل در ایتا نیازمند تأیید دقیق؛ نسخه اصلاح‌شده تأیید تازه می‌خواهد."},
    "S15": {"workflow_id":"W-15","business_stage_id":"A-15","specialist_title":"سنجش و بهبود","acceptance":"KPI از داده واقعی؛ محدودیت نمونه و هزینه پنهان ثبت؛ بهبود قابل ردیابی.","decision":"بازگشت به مرحله مرتبط یا پیشنهاد توسعه.","owner_gate":"تغییر راهبرد، محصول یا دامنه با تصمیم مالک."},
}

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
            revision INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS workflow_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, stage_id TEXT NOT NULL,
            old_status TEXT NOT NULL, new_status TEXT NOT NULL,
            evidence TEXT NOT NULL DEFAULT '', reason TEXT NOT NULL DEFAULT '',
            revision INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL
        );
        """)
        # Add revision counters to existing local databases without resetting user data.
        for table in ("workflow_stages", "workflow_events"):
            columns = {row["name"] for row in self.db.execute(f"PRAGMA table_info({table})")}
            if "revision" not in columns:
                self.db.execute(
                    f"ALTER TABLE {table} ADD COLUMN revision INTEGER NOT NULL DEFAULT 1"
                )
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
            # Refresh static labels after an application upgrade without changing
            # user-owned status, evidence, reason, or audit history.
            self.db.execute(
                """UPDATE workflow_stages
                SET title=?, purpose=?, output=?, updated_at=?
                WHERE stage_id=? AND (title<>? OR purpose<>? OR output<>?)""",
                (stage.title, stage.purpose, stage.output, utc_now(), stage.id,
                 stage.title, stage.purpose, stage.output),
            )
        self.db.commit()

    def _status(self, stage_id: str) -> str:
        row = self.db.execute(
            "SELECT status,revision,evidence FROM workflow_stages WHERE stage_id=?", (stage_id,)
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
            item.update(SPECIALIST_DETAILS.get(stage.id, {}))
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
            "SELECT status,revision,evidence FROM workflow_stages WHERE stage_id=?", (stage_id,)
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
            """INSERT INTO workflow_events(stage_id,old_status,new_status,evidence,reason,revision,created_at)
            VALUES(?,?,?,?,?,?,?)""",
            (stage_id, old_status, new_status, evidence.strip(), reason.strip(), row["revision"], utc_now()),
        )
        self.db.commit()


    def reopen_stage(self, stage_id: str, *, reason: str) -> None:
        """Open a new audited revision and reset every dependent stage.

        Prior evidence remains in workflow_events; current evidence is cleared.
        This supports specialist feedback loops without silently editing a
        completed stage or leaving downstream completions attached to stale inputs.
        """
        from .store import utc_now

        reason = reason.strip()
        if not reason:
            raise WorkflowError("برای بازگشایی مرحله، دلیل بازنگری الزامی است.")
        known = {stage.id for stage in STAGES}
        if stage_id not in known:
            raise WorkflowError(f"مرحله {stage_id} شناخته‌شده نیست.")

        descendants: set[str] = set()
        changed = True
        while changed:
            changed = False
            for stage in STAGES:
                if stage.id == stage_id or stage.id in descendants:
                    continue
                if any(dep == stage_id or dep in descendants for dep in stage.dependencies):
                    descendants.add(stage.id)
                    changed = True

        targets = [stage_id] + [s.id for s in STAGES if s.id in descendants]
        now = utc_now()
        for target in targets:
            row = self.db.execute(
                "SELECT status,evidence,revision FROM workflow_stages WHERE stage_id=?",
                (target,),
            ).fetchone()
            if row is None:
                continue
            old_status = row["status"]
            if target == stage_id:
                new_revision = row["revision"] + 1
                event_reason = f"بازگشایی نسخه {new_revision}: {reason}"
            else:
                new_revision = row["revision"] + (1 if old_status != "not_started" else 0)
                event_reason = f"بازنشانی وابسته به بازنگری {stage_id}: {reason}"
            if target != stage_id and old_status == "not_started":
                continue
            self.db.execute(
                """UPDATE workflow_stages
                SET status='not_started',evidence='',reason=?,revision=?,updated_at=?
                WHERE stage_id=?""",
                (event_reason, new_revision, now, target),
            )
            self.db.execute(
                """INSERT INTO workflow_events
                (stage_id,old_status,new_status,evidence,reason,revision,created_at)
                VALUES(?,?,?,?,?,?,?)""",
                (target, old_status, "not_started", row["evidence"],
                 event_reason, new_revision, now),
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
