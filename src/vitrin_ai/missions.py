"""Mission intake and work-package persistence for the v0.3.6 owner-first desktop."""

from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from .browser import app_data_dir
from .store import utc_now


MISSION_SCOPES = {
    "business": "همه فعالیت‌های کسب‌وکار",
    "private_messages": "بررسی پیام‌های شخصی",
    "channel_management": "مدیریت کانال و محتوای آن",
    "channel_content": "تولید محتوای کانال",
    "marketing": "بازاریابی و جذب مخاطب",
    "sales": "فروش و پیگیری سرنخ‌ها",
    "customer_operations": "مدیریت مشتریان",
    "projects": "مدیریت پروژه‌ها و تحویل",
    "market_research": "تحقیق بازار و فرصت‌ها",
    "custom_project": "پروژه اختصاصی",
}

PLAN_TEMPLATES = {
    "business": [
        "مرور وضعیت و شواهد موجود کسب‌وکار",
        "شناسایی فرصت‌ها و اولویت‌های قابل اقدام",
        "ارزیابی توان، محدودیت و ریسک هر اقدام",
        "تهیه برنامه اجرایی و خروجی‌های قابل سنجش",
        "اجرای کارهای مجاز و کنترل کیفیت",
        "گزارش نتیجه و درخواست تصمیم‌های ضروری",
    ],
    "private_messages": [
        "بررسی وضعیت اتصال و دسترسی مجاز به پیام‌های شخصی",
        "دسته‌بندی پیام‌ها و استخراج موارد نیازمند توجه",
        "تهیه پیش‌نویس پاسخ برای موارد لازم",
        "نمایش پیام‌ها و پاسخ‌های پیشنهادی برای تصمیم مالک",
    ],
    "channel_management": [
        "بررسی وضعیت کانال و محتوای منتشرشده",
        "تحلیل موضوعات و نیاز مخاطب",
        "تهیه تقویم و پیش‌نویس محتوای کانال",
        "کنترل منبع، صحت و کیفیت محتوا",
        "آماده‌سازی بسته انتشار و درخواست تأیید مالک",
    ],
    "channel_content": [
        "تعیین موضوع و هدف محتوایی",
        "جمع‌آوری منابع و بررسی صحت اطلاعات",
        "تولید پیش‌نویس و نسخه‌های مناسب کانال",
        "بازبینی نگارشی، factual و حقوق محتوا",
        "ارائه نسخه نهایی برای تأیید انتشار",
    ],
    "marketing": [
        "بررسی جایگاه برند و وضعیت فعلی جذب مخاطب",
        "شناسایی فرصت‌های بازاریابی و کانال‌های مناسب",
        "طراحی آزمایش‌ها و برنامه‌های جذب مخاطب",
        "تولید دارایی‌ها و پیش‌نویس‌های بازاریابی",
        "ارزیابی نتایج و پیشنهاد بهبود",
    ],
    "sales": [
        "مرور سرنخ‌ها و فرصت‌های فروش موجود",
        "ارزیابی نیاز، تناسب و آمادگی هر سرنخ",
        "آماده‌سازی پیشنهادها و پیش‌نویس پیگیری",
        "بررسی محدودیت توان تحویل و ریسک تعهد",
        "گزارش فرصت‌ها و موارد نیازمند تصمیم مالک",
    ],
    "customer_operations": [
        "مرور وضعیت مشتریان و تعاملات ثبت‌شده",
        "شناسایی درخواست‌ها، مسائل و پیگیری‌های معوق",
        "تهیه پاسخ‌ها و برنامه‌های پیگیری پیشنهادی",
        "کنترل کیفیت و رعایت سیاست‌های ارتباطی",
        "گزارش موارد نیازمند تأیید یا رسیدگی",
    ],
    "projects": [
        "مرور پروژه‌ها، تعهدات و خروجی‌های جاری",
        "شناسایی تأخیرها، وابستگی‌ها و موانع",
        "برنامه‌ریزی مجدد بسته‌های کاری به‌صورت داخلی",
        "ارزیابی کیفیت و کامل‌بودن خروجی‌ها",
        "گزارش پیشرفت و موارد نیازمند تصمیم",
    ],
    "market_research": [
        "پایش بازار، رقبا و تغییرات مرتبط",
        "شناسایی نیازها و فرصت‌های بالقوه",
        "گردآوری و ارزیابی شواهد و منابع",
        "رتبه‌بندی فرصت‌ها بر اساس ارزش و امکان اجرا",
        "ارائه یافته‌ها و پیشنهادهای مستند",
    ],
    "custom_project": [
        "خواندن شرح پروژه و مستندات پیوست",
        "استخراج هدف، دامنه، معیار پذیرش و ابهام‌ها",
        "ساخت برنامه و تقسیم پروژه به بسته‌های کاری",
        "اجرای مرحله‌ای و ثبت نسخه خروجی‌ها",
        "آزمون، بازبینی و اصلاح بر اساس بازخورد",
        "تحویل نهایی همراه با گزارش و مستندات",
    ],
}


class MissionError(ValueError):
    pass


class MissionManager:
    """Persists owner-directed missions and their generated execution outlines.

    This is an intake and orchestration record, not an autonomous executor.
    Runs remain waiting_for_executor until a consented model and tested tools
    are wired into the runtime.
    """

    def __init__(self, store):
        self.store = store
        self.db = store.db
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS mission_runs (
            id TEXT PRIMARY KEY,
            mode TEXT NOT NULL,
            scope TEXT NOT NULL,
            title TEXT NOT NULL,
            brief TEXT NOT NULL DEFAULT '',
            attachments_json TEXT NOT NULL DEFAULT '[]',
            plan_json TEXT NOT NULL DEFAULT '[]',
            status TEXT NOT NULL DEFAULT 'waiting_for_executor',
            blocker TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS mission_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mission_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY(mission_id) REFERENCES mission_runs(id)
        );
        CREATE TABLE IF NOT EXISTS mission_steps (
            id TEXT PRIMARY KEY,
            mission_id TEXT NOT NULL,
            sequence INTEGER NOT NULL,
            title TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'waiting_for_executor',
            result TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(mission_id) REFERENCES mission_runs(id)
        );
        """)
        columns = {row["name"] for row in self.db.execute("PRAGMA table_info(mission_runs)")}
        if "parent_mission_id" not in columns:
            self.db.execute("ALTER TABLE mission_runs ADD COLUMN parent_mission_id TEXT")
        self.db.commit()

    def create(
        self,
        *,
        scope: str,
        title: str = "",
        brief: str = "",
        attachment_paths: list[str] | tuple[str, ...] = (),
    ) -> str:
        if scope not in MISSION_SCOPES:
            raise MissionError("حوزه مأموریت معتبر نیست.")
        mode = "project" if scope == "custom_project" else "business"
        brief = brief.strip()
        title = title.strip()
        if mode == "project" and not brief:
            raise MissionError("برای پروژه اختصاصی، شرح هدف و نتیجه مورد انتظار الزامی است.")
        if mode != "project" and (brief or attachment_paths):
            raise MissionError("شرح پروژه و مستندات فقط در حالت پروژه اختصاصی پذیرفته می‌شود.")
        if mode == "project" and not title:
            title = brief.splitlines()[0][:100].strip() or "پروژه اختصاصی"

        mission_id = uuid.uuid4().hex
        base = app_data_dir() / "missions" / mission_id / "files"
        copied: list[dict[str, Any]] = []
        total_bytes = 0
        try:
            for raw in attachment_paths:
                source = Path(raw).expanduser().resolve(strict=True)
                if not source.is_file():
                    raise MissionError(f"فایل پیوست معتبر نیست: {source.name}")
                size = source.stat().st_size
                total_bytes += size
                if size > 100 * 1024 * 1024 or total_bytes > 300 * 1024 * 1024:
                    raise MissionError("حجم پیوست‌ها بیش از حد مجاز است (۱۰۰ مگابایت برای هر فایل و ۳۰۰ مگابایت مجموع).")
                base.mkdir(parents=True, exist_ok=True)
                target = base / f"{len(copied)+1:02d}_{source.name}"
                shutil.copy2(source, target)
                digest = hashlib.sha256(target.read_bytes()).hexdigest()
                copied.append({
                    "name": source.name,
                    "stored_path": str(target),
                    "size_bytes": size,
                    "sha256": digest,
                })
            now = utc_now()
            plan = PLAN_TEMPLATES[scope]
            blocker = (
                "عامل اجرای مأموریت هنوز به مدل هوش مصنوعیِ مورد تأیید مالک و ابزارهای آزموده‌شده متصل نیست. "
                "شرح و برنامه ذخیره شده‌اند، اما اجرای خودکار آغاز نشده است."
            )
            self.db.execute(
                """INSERT INTO mission_runs
                (id,mode,scope,title,brief,attachments_json,plan_json,status,blocker,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (mission_id, mode, scope, title or MISSION_SCOPES[scope], brief,
                 json.dumps(copied, ensure_ascii=False), json.dumps(plan, ensure_ascii=False),
                 "waiting_for_executor", blocker, now, now),
            )
            for index, step_title in enumerate(plan, start=1):
                self.db.execute(
                    """INSERT INTO mission_steps
                    (id,mission_id,sequence,title,status,created_at,updated_at)
                    VALUES(?,?,?,?,?,?,?)""",
                    (f"{mission_id}:{index}", mission_id, index, step_title,
                     "waiting_for_executor", now, now),
                )
            self.db.execute(
                """INSERT INTO mission_events(mission_id,event_type,detail,created_at)
                VALUES(?,?,?,?)""",
                (mission_id, "mission.created", json.dumps({
                    "scope": scope, "title": title or MISSION_SCOPES[scope],
                    "attachment_count": len(copied),
                }, ensure_ascii=False), now),
            )
            self.db.commit()
            return mission_id
        except Exception:
            shutil.rmtree(base.parent, ignore_errors=True)
            raise

    def create_revision(self, mission_id: str, feedback: str) -> str:
        feedback = feedback.strip()
        if not feedback:
            raise MissionError("شرح اصلاحات را وارد کن.")
        parent = self.get(mission_id)
        if parent is None:
            raise MissionError("مأموریت قبلی پیدا نشد.")
        if parent["status"] != "completed":
            raise MissionError("فقط خروجی تحویل‌شده قابل اصلاح است.")
        rows = self.db.execute(
            "SELECT result FROM mission_steps WHERE mission_id=? AND result<>'' ORDER BY sequence DESC",
            (mission_id,),
        ).fetchall()
        if not rows:
            raise MissionError("مرجع فایل تحویل قبلی پیدا نشد؛ امکان ساخت نسخه اصلاحی نیست.")
        try:
            delivery = json.loads(rows[0]["result"])
            artifact_path = Path(delivery["artifact_path"])
        except (ValueError, KeyError, TypeError):
            raise MissionError("اطلاعات تحویل قبلی معتبر نیست.") from None
        if not artifact_path.is_file():
            raise MissionError("فایل تحویل قبلی در فضای محلی پیدا نشد.")
        attachments = [item["stored_path"] for item in parent["attachments"]]
        attachments.append(str(artifact_path))
        brief = (
            f"{parent['brief']}\\n\\n"
            "## بازخورد مالک برای نسخه اصلاحی\\n"
            f"{feedback}\\n\\n"
            "نسخه تحویل قبلی را نیز در مستندات داری؛ ایرادها را برطرف کن و خروجی کامل و اصلاح‌شده ارائه بده."
        )
        revised_id = self.create(
            scope=parent["scope"],
            title=f"{parent['title']} — نسخه اصلاحی",
            brief=brief,
            attachment_paths=attachments,
        )
        now = utc_now()
        self.db.execute(
            "UPDATE mission_runs SET parent_mission_id=? WHERE id=?",
            (mission_id, revised_id),
        )
        self.db.execute(
            "INSERT INTO mission_events(mission_id,event_type,detail,created_at) VALUES(?,?,?,?)",
            (revised_id, "mission.revision_created",
             json.dumps({"parent_mission_id": mission_id, "feedback": feedback}, ensure_ascii=False), now),
        )
        self.db.commit()
        return revised_id

    def list_runs(self, limit: int = 30) -> list[dict[str, Any]]:
        rows = self.db.execute(
            "SELECT * FROM mission_runs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["attachments"] = json.loads(item.pop("attachments_json"))
            item["plan"] = json.loads(item.pop("plan_json"))
            result.append(item)
        return result

    def list_steps(self, limit: int = 200) -> list[dict[str, Any]]:
        rows = self.db.execute(
            """SELECT s.*,m.title AS mission_title,m.scope AS mission_scope
               FROM mission_steps s JOIN mission_runs m ON m.id=s.mission_id
               ORDER BY m.created_at DESC,s.sequence ASC LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]

    def get(self, mission_id: str) -> dict[str, Any] | None:
        row = self.db.execute("SELECT * FROM mission_runs WHERE id=?", (mission_id,)).fetchone()
        if row is None:
            return None
        item = dict(row)
        item["attachments"] = json.loads(item.pop("attachments_json"))
        item["plan"] = json.loads(item.pop("plan_json"))
        return item
