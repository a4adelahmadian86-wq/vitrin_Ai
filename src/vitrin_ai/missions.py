"""Mission intake and work-package persistence for the owner-first desktop."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Any

from .browser import app_data_dir
from .store import utc_now
from .workflow import STAGES


SUPPORTED_MISSION_SCOPES = frozenset({
    "channel_management", "channel_content", "marketing", "market_research",
})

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
    # Whole-business execution follows the complete, governed 15-stage registry.
    # Every output remains a draft; the executor never grants owner decisions.
    "business": [stage.title for stage in STAGES],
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

    Missions may use the configured owner-approved Groq draft executor or the
    visible manual ChatGPT Web handoff. Only the manual path requires the owner to return the response to Vitrin. Neither route performs external actions.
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
        CREATE TABLE IF NOT EXISTS mission_research_sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mission_id TEXT NOT NULL,
            query TEXT NOT NULL,
            engine TEXT NOT NULL,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            snippet TEXT NOT NULL DEFAULT '',
            collected_at TEXT NOT NULL,
            evidence_level TEXT NOT NULL DEFAULT 'search_snippet_unverified',
            FOREIGN KEY(mission_id) REFERENCES mission_runs(id),
            UNIQUE(mission_id, url)
        );
        CREATE TABLE IF NOT EXISTS mission_research_pages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mission_id TEXT NOT NULL,
            query TEXT NOT NULL,
            engine TEXT NOT NULL,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            visible_text TEXT NOT NULL,
            collected_at TEXT NOT NULL,
            evidence_level TEXT NOT NULL DEFAULT 'visible_page_capture_unverified',
            FOREIGN KEY(mission_id) REFERENCES mission_runs(id),
            UNIQUE(mission_id, url)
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
        if scope not in SUPPORTED_MISSION_SCOPES:
            if scope not in MISSION_SCOPES:
                raise MissionError("حوزه مأموریت معتبر نیست.")
            raise MissionError(
                "این نسخه فقط مأموریت‌های مرتبط با محتوای کانال، بازاریابی و تحقیق محتوایی را می‌پذیرد؛ "
                "پروژه، پیام شخصی و سایر عملیات خارج از دامنه هستند."
            )
        mode = "project" if scope == "custom_project" else "business"
        brief = brief.strip()
        title = title.strip()
        if mode == "project" and not brief:
            raise MissionError("برای پروژه اختصاصی، شرح هدف و نتیجه مورد انتظار الزامی است.")
        # Channel missions may carry owner briefs and source assets (including revisions).
        # Project scopes are rejected above, so these files can only support content work.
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
                source_stat = source.stat()
                size = source_stat.st_size
                total_bytes += size
                if size > 100 * 1024 * 1024 or total_bytes > 300 * 1024 * 1024:
                    raise MissionError("حجم پیوست‌ها بیش از حد مجاز است (۱۰۰ مگابایت برای هر فایل و ۳۰۰ مگابایت مجموع).")
                base.mkdir(parents=True, exist_ok=True)
                target = base / f"{len(copied)+1:02d}_{source.name}"
                digest = hashlib.sha256()
                copied_size = 0
                with source.open("rb") as source_file, target.open("xb") as target_file:
                    opened_stat = os.fstat(source_file.fileno())
                    if (
                        opened_stat.st_size != source_stat.st_size
                        or opened_stat.st_mtime_ns != source_stat.st_mtime_ns
                    ):
                        raise MissionError("فایل پیوست پیش از کپی تغییر کرد؛ مأموریت ثبت نشد.")
                    for chunk in iter(lambda: source_file.read(1024 * 1024), b""):
                        copied_size += len(chunk)
                        if copied_size > size or copied_size > 100 * 1024 * 1024:
                            raise MissionError("فایل پیوست هنگام کپی تغییر کرد یا از سقف مجاز گذشت.")
                        target_file.write(chunk)
                        digest.update(chunk)
                    final_stat = os.fstat(source_file.fileno())
                if (
                    copied_size != size
                    or final_stat.st_size != source_stat.st_size
                    or final_stat.st_mtime_ns != opened_stat.st_mtime_ns
                ):
                    raise MissionError("فایل پیوست هنگام کپی تغییر کرد؛ مأموریت ثبت نشد.")
                copied.append({
                    "name": source.name,
                    "stored_path": str(target),
                    "size_bytes": copied_size,
                    "sha256": digest.hexdigest(),
                })
            now = utc_now()
            plan = PLAN_TEMPLATES[scope]
            blocker = (
                "مأموریت ثبت شده است و تا آماده‌شدن مسیر اجرای مجاز، در صف محلی می‌ماند."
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
            f"{parent['brief']}\n\n"
            "## بازخورد مالک برای نسخه اصلاحی\n"
            f"{feedback}\n\n"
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

    def save_research_sources(self, mission_id: str, sources: list[Any]) -> int:
        """Replace only this mission's candidate public-search sources."""
        if self.get(mission_id) is None:
            raise MissionError("مأموریت برای ثبت منابع تحقیق پیدا نشد.")
        normalized = []
        for source in sources:
            item = source if isinstance(source, dict) else source.__dict__
            required = ("query", "engine", "title", "url", "snippet", "collected_at")
            if any(not str(item.get(key, "")).strip() for key in required):
                raise MissionError("یکی از منابع تحقیق ناقص است؛ ثبت منابع متوقف شد.")
            if item.get("evidence_level", "search_snippet_unverified") != "search_snippet_unverified":
                raise MissionError("سطح اعتبار منبع جست‌وجو نامعتبر است.")
            normalized.append(item)
        self.db.execute("DELETE FROM mission_research_sources WHERE mission_id=?", (mission_id,))
        for item in normalized:
            self.db.execute(
                """INSERT INTO mission_research_sources
                (mission_id,query,engine,title,url,snippet,collected_at,evidence_level)
                VALUES(?,?,?,?,?,?,?,?)""",
                (mission_id, item["query"], item["engine"], item["title"], item["url"],
                 item["snippet"], item["collected_at"], "search_snippet_unverified"),
            )
        self.db.execute(
            """INSERT INTO mission_events(mission_id,event_type,detail,created_at)
               VALUES(?,?,?,?)""",
            (mission_id, "mission.research_sources_saved",
             json.dumps({"count": len(normalized), "evidence_level": "search_snippet_unverified"},
                        ensure_ascii=False), utc_now()),
        )
        self.db.commit()
        return len(normalized)

    def save_research_pages(self, mission_id: str, pages: list[Any]) -> int:
        """Replace only this mission's bounded visible-page captures."""
        if self.get(mission_id) is None:
            raise MissionError("مأموریت برای ثبت متن صفحات پیدا نشد.")
        normalized = []
        for page in pages:
            item = page if isinstance(page, dict) else page.__dict__
            required = ("query", "engine", "title", "url", "visible_text", "collected_at")
            if any(not str(item.get(key, "")).strip() for key in required):
                raise MissionError("یکی از متن‌های صفحه ناقص است؛ ثبت متوقف شد.")
            if item.get("evidence_level", "visible_page_capture_unverified") != "visible_page_capture_unverified":
                raise MissionError("سطح اعتبار متن صفحه نامعتبر است.")
            if len(str(item["visible_text"])) > 6000:
                raise MissionError("متن صفحه از سقف مجاز بیشتر است.")
            normalized.append(item)
        self.db.execute("DELETE FROM mission_research_pages WHERE mission_id=?", (mission_id,))
        for item in normalized:
            self.db.execute(
                """INSERT INTO mission_research_pages
                (mission_id,query,engine,title,url,visible_text,collected_at,evidence_level)
                VALUES(?,?,?,?,?,?,?,?)""",
                (mission_id, item["query"], item["engine"], item["title"], item["url"],
                 item["visible_text"], item["collected_at"], "visible_page_capture_unverified"),
            )
        self.db.execute(
            """INSERT INTO mission_events(mission_id,event_type,detail,created_at)
               VALUES(?,?,?,?)""",
            (mission_id, "mission.research_pages_saved",
             json.dumps({"count": len(normalized), "evidence_level": "visible_page_capture_unverified"},
                        ensure_ascii=False), utc_now()),
        )
        self.db.commit()
        return len(normalized)

    def list_research_pages(self, mission_id: str) -> list[dict[str, Any]]:
        if self.get(mission_id) is None:
            raise MissionError("مأموریت پیدا نشد.")
        rows = self.db.execute(
            """SELECT query,engine,title,url,visible_text,collected_at,evidence_level
               FROM mission_research_pages WHERE mission_id=? ORDER BY collected_at,url""",
            (mission_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def list_research_sources(self, mission_id: str) -> list[dict[str, Any]]:
        if self.get(mission_id) is None:
            raise MissionError("مأموریت پیدا نشد.")
        rows = self.db.execute(
            """SELECT query,engine,title,url,snippet,collected_at,evidence_level
               FROM mission_research_sources WHERE mission_id=? ORDER BY collected_at,url""",
            (mission_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def has_event(self, mission_id: str, event_type: str) -> bool:
        if self.get(mission_id) is None:
            raise MissionError("مأموریت برای بررسی رویداد پیدا نشد.")
        row = self.db.execute(
            "SELECT 1 FROM mission_events WHERE mission_id=? AND event_type=? LIMIT 1",
            (mission_id, event_type),
        ).fetchone()
        return row is not None

    def claim_event(self, mission_id: str, event_type: str, detail: str = "") -> bool:
        """Atomically insert a one-shot mission event across app/database connections."""
        if not event_type.startswith("mission.") or len(event_type) > 100:
            raise MissionError("نوع رویداد مأموریت معتبر نیست.")
        if self.get(mission_id) is None:
            raise MissionError("مأموریت برای رزرو رویداد پیدا نشد.")
        try:
            self.db.execute("BEGIN IMMEDIATE")
            existing = self.db.execute(
                "SELECT 1 FROM mission_events WHERE mission_id=? AND event_type=? LIMIT 1",
                (mission_id, event_type),
            ).fetchone()
            if existing is not None:
                self.db.rollback()
                return False
            self.db.execute(
                """INSERT INTO mission_events(mission_id,event_type,detail,created_at)
                   VALUES(?,?,?,?)""",
                (mission_id, event_type, detail[:4000], utc_now()),
            )
            self.db.commit()
            return True
        except MissionError:
            if self.db.in_transaction:
                self.db.rollback()
            raise
        except Exception as exc:
            if self.db.in_transaction:
                self.db.rollback()
            raise MissionError(
                "ثبت امن تلاش یک‌باره انجام نشد؛ برای جلوگیری از ارسال تکراری، اجرای خودکار متوقف شد."
            ) from exc

    def release_chatgpt_submission_attempt(self, mission_id: str) -> bool:
        """Release only a known pre-submit reservation; never clear an ambiguous send marker."""
        event_type = "mission.chatgpt_web_submission_attempted"
        expected_detail = (
            "Automatic visible ChatGPT submission attempt reserved before browser interaction."
        )
        if self.get(mission_id) is None:
            raise MissionError("مأموریت برای آزادسازی رزرو ارسال پیدا نشد.")
        try:
            self.db.execute("BEGIN IMMEDIATE")
            cursor = self.db.execute(
                """DELETE FROM mission_events
                   WHERE mission_id=? AND event_type=? AND detail=?""",
                (mission_id, event_type, expected_detail),
            )
            self.db.commit()
            return cursor.rowcount == 1
        except Exception as exc:
            if self.db.in_transaction:
                self.db.rollback()
            raise MissionError(
                "آزادسازی امن رزرو ارسال ناموفق بود؛ برای جلوگیری از ارسال تکراری، اجرای خودکار دوباره فعال نشد."
            ) from exc

    def record_event(self, mission_id: str, event_type: str, detail: str = "") -> None:
        if not event_type.startswith("mission.") or len(event_type) > 100:
            raise MissionError("نوع رویداد مأموریت معتبر نیست.")
        if self.get(mission_id) is None:
            raise MissionError("مأموریت برای ثبت رویداد پیدا نشد.")
        self.db.execute(
            """INSERT INTO mission_events(mission_id,event_type,detail,created_at)
               VALUES(?,?,?,?)""",
            (mission_id, event_type, detail[:4000], utc_now()),
        )
        self.db.commit()

    def list_steps(self, limit: int = 200) -> list[dict[str, Any]]:
        rows = self.db.execute(
            """SELECT s.*,m.title AS mission_title,m.scope AS mission_scope
               FROM mission_steps s JOIN mission_runs m ON m.id=s.mission_id
               ORDER BY m.created_at DESC,s.sequence ASC LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]

    def _upgrade_pristine_business_plan(self, row: Any) -> None:
        if row["scope"] != "business" or row["status"] != "waiting_for_executor":
            return
        current_plan = [stage.title for stage in STAGES]
        old_plan = json.loads(row["plan_json"])
        if old_plan == current_plan:
            return
        steps = self.db.execute(
            "SELECT * FROM mission_steps WHERE mission_id=? ORDER BY sequence",
            (row["id"],),
        ).fetchall()
        if len(steps) != len(old_plan) or any(
            step["status"] != "waiting_for_executor" or step["result"]
            for step in steps
        ):
            return
        now = utc_now()
        self.db.execute("DELETE FROM mission_steps WHERE mission_id=?", (row["id"],))
        for index, title in enumerate(current_plan, start=1):
            self.db.execute(
                """INSERT INTO mission_steps
                   (id,mission_id,sequence,title,status,created_at,updated_at)
                   VALUES(?,?,?,?,?,?,?)""",
                (f"{row['id']}:{index}", row["id"], index, title,
                 "waiting_for_executor", now, now),
            )
        self.db.execute(
            "UPDATE mission_runs SET plan_json=?,updated_at=? WHERE id=?",
            (json.dumps(current_plan, ensure_ascii=False), now, row["id"]),
        )
        self.db.execute(
            """INSERT INTO mission_events(mission_id,event_type,detail,created_at)
               VALUES(?,?,?,?)""",
            (row["id"], "mission.plan_upgraded",
             json.dumps({"from_stage_count": len(old_plan),
                         "to_stage_count": len(current_plan)}, ensure_ascii=False), now),
        )
        self.db.commit()

    def get(self, mission_id: str) -> dict[str, Any] | None:
        row = self.db.execute("SELECT * FROM mission_runs WHERE id=?", (mission_id,)).fetchone()
        if row is None:
            return None
        self._upgrade_pristine_business_plan(row)
        row = self.db.execute("SELECT * FROM mission_runs WHERE id=?", (mission_id,)).fetchone()
        item = dict(row)
        item["attachments"] = json.loads(item.pop("attachments_json"))
        item["plan"] = json.loads(item.pop("plan_json"))
        return item
