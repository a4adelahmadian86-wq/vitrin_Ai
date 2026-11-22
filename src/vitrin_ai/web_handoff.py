from __future__ import annotations

import hashlib
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from .missions import MISSION_SCOPES, MissionError
from .store import utc_now


class ChatGPTWebHandoffError(RuntimeError):
    """A safe, owner-mediated handoff to the signed-in ChatGPT website."""


class ChatGPTWebHandoff:
    """Prepare prompts for ChatGPT Web and import owner-pasted responses.

    This deliberately does not automate ChatGPT's website, inspect browser
    storage, read cookies, or call a paid API. The owner sends the prompt and
    returns the response through the visible Firefox UI.
    """

    MAX_FILE_CHARS = 40_000
    MAX_TOTAL_CONTEXT = 100_000
    MIN_RESPONSE_CHARS = 300

    def __init__(self, store, output_root: Path):
        self.store = store
        self.db = store.db
        self.output_root = Path(output_root)

    @staticmethod
    def _extract_docx(path: Path) -> str:
        with zipfile.ZipFile(path) as archive:
            raw = archive.read("word/document.xml")
        root = ElementTree.fromstring(raw)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paragraphs = []
        for paragraph in root.findall(".//w:p", ns):
            value = "".join(node.text or "" for node in paragraph.findall(".//w:t", ns))
            if value.strip():
                paragraphs.append(value)
        return "\n".join(paragraphs)

    def _read_attachments(self, mission: dict[str, Any]) -> str:
        chunks: list[str] = []
        total = 0
        for item in mission["attachments"]:
            path = Path(item["stored_path"])
            if not path.is_file():
                raise ChatGPTWebHandoffError(f"فایل مستندات پیدا نشد: {item['name']}")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != item["sha256"]:
                raise ChatGPTWebHandoffError(f"محتوای فایل پس از ثبت تغییر کرده است: {item['name']}")
            suffix = path.suffix.lower()
            if suffix == ".docx":
                text = self._extract_docx(path)
            elif suffix in {".md", ".txt", ".csv", ".json", ".yaml", ".yml", ".xml", ".html"}:
                text = path.read_text(encoding="utf-8-sig")
            else:
                raise ChatGPTWebHandoffError(
                    f"قالب فایل «{item['name']}» هنوز استخراج متن آزموده‌شده ندارد؛ "
                    "برای جلوگیری از نادیده‌گرفتن مستندات، آماده‌سازی متوقف شد."
                )
            text = text[:self.MAX_FILE_CHARS]
            total += len(text)
            if total > self.MAX_TOTAL_CONTEXT:
                raise ChatGPTWebHandoffError("حجم متن مستندات از سقف امن پردازش این نسخه بیشتر است.")
            chunks.append(f"\n--- سند: {item['name']} ---\n{text}")
        return "\n".join(chunks)

    def prepare(self, mission_id: str) -> str:
        row = self.db.execute("SELECT * FROM mission_runs WHERE id=?", (mission_id,)).fetchone()
        if row is None:
            raise MissionError("مأموریت پیدا نشد.")
        mission = dict(row)
        if mission["status"] not in {"waiting_for_executor", "waiting_for_web_response"}:
            raise ChatGPTWebHandoffError("این مأموریت در وضعیت آماده ارسال به ChatGPT Web نیست.")
        mission["attachments"] = json.loads(mission.pop("attachments_json"))
        mission["plan"] = json.loads(mission.pop("plan_json"))
        documents = self._read_attachments(mission)
        scope = mission["scope"]
        label = MISSION_SCOPES.get(scope, scope)
        system = (
            "تو عامل اجرایی داخلی Vitrin AI هستی. درخواست را واقعاً انجام بده، نه اینکه فقط یک "
            "برنامه کلی پیشنهاد کنی. از تمام شواهد و فایل‌های پیوست‌شده استفاده کن. اگر برای بخشی "
            "دسترسی یا داده کافی نداری، آن بخش را صادقانه مسدود اعلام کن و کارهای ممکن را انجام بده. "
            "منبع، داده، نتیجه آزمون یا اقدام انجام‌نشده را جعل نکن. هیچ پیام، ایمیل یا محتوایی را "
            "ارسال/منتشر نکن؛ هیچ خرید، پرداخت، تعهد مالی یا اقدام برگشت‌ناپذیر انجام نده. "
            "هر اقدام بیرونی را فقط به شکل پیش‌نویس آماده کن تا مالک جداگانه تأیید کند. "
            "خروجی فارسی، کامل، اجرایی و قابل تحویل باشد."
        )
        prompt = (
            f"{system}\n\n"
            f"# مأموریت ویترین: {mission['title']}\n"
            f"حوزه: {label}\n"
            f"شرح و هدف: {mission['brief'] or 'بررسی و اجرای مستقل این حوزه بر اساس شواهد موجود'}\n\n"
            f"## برنامه داخلی اولیه\n"
            + "\n".join(f"- {step}" for step in mission["plan"])
            + f"\n\n## مستندات مالک\n{documents or 'مستندی پیوست نشده است.'}"
            + "\n\n## شیوه تحویل الزامی\n"
            "کار را تا حد ممکن انجام بده و نتیجه واقعی را ارائه کن. پاسخ را به شکل یک سند Markdown "
            "کامل با این بخش‌ها تحویل بده: ۱) خلاصه نتیجه، ۲) کارهای واقعاً انجام‌شده، ۳) خروجی‌ها "
            "و محتوای کامل آن‌ها، ۴) شواهد و منابع، ۵) کنترل کیفیت و نتیجه آزمون‌ها، "
            "۶) موارد انجام‌نشده و علت، ۷) فرض‌ها و محدودیت‌ها، ۸) تصمیم‌ها یا تأییدهای لازم از مالک. "
            "وضعیت کارهای انجام‌نشده را تکمیل‌شده جلوه نده. از پاسخ کوتاه یا صرفاً توصیه‌ای خودداری کن."
        )
        now = utc_now()
        self.db.execute(
            "UPDATE mission_runs SET status='waiting_for_web_response',blocker=?,updated_at=? WHERE id=?",
            ("پرامپت آماده است؛ پاسخ باید از صفحه ChatGPT در Firefox به ویترین برگردانده شود.", now, mission_id),
        )
        self.db.execute(
            "UPDATE mission_steps SET status='planned',updated_at=? WHERE mission_id=?",
            (now, mission_id),
        )
        self.db.execute(
            "INSERT INTO mission_events(mission_id,event_type,detail,created_at) VALUES(?,?,?,?)",
            (mission_id, "mission.chatgpt_web_prompt_prepared",
             "پرامپت آماده و برای ارسال دستی در ChatGPT Web به مالک تحویل شد؛ هیچ API یا اتوماسیون وب استفاده نشد.", now),
        )
        self.db.commit()
        return prompt

    def deliver(self, mission_id: str, response_text: str) -> dict[str, Any]:
        response_text = response_text.strip()
        if len(response_text) < self.MIN_RESPONSE_CHARS:
            raise ChatGPTWebHandoffError(
                f"پاسخ برای ثبت تحویل کوتاه است؛ حداقل {self.MIN_RESPONSE_CHARS} نویسه لازم است."
            )
        row = self.db.execute("SELECT * FROM mission_runs WHERE id=?", (mission_id,)).fetchone()
        if row is None:
            raise MissionError("مأموریت پیدا نشد.")
        mission = dict(row)
        if mission["status"] != "waiting_for_web_response":
            raise ChatGPTWebHandoffError("این مأموریت در انتظار پاسخ ChatGPT Web نیست.")
        folder = self.output_root / mission_id
        folder.mkdir(parents=True, exist_ok=True)
        version = 1 + len(list(folder.glob("delivery-v*.md")))
        target = folder / f"delivery-v{version}.md"
        header = (
            f"# {mission['title']}\n\n"
            f"- Mission: `{mission_id}`\n"
            f"- Scope: {MISSION_SCOPES.get(mission['scope'], mission['scope'])}\n"
            "- AI: ChatGPT Web (owner-mediated; manually returned response)\n"
            f"- Imported: {utc_now()}\n\n---\n\n"
        )
        target.write_text(header + response_text + "\n", encoding="utf-8")
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        result = {
            "artifact_path": str(target),
            "artifact_sha256": digest,
            "model": "ChatGPT Web (model not asserted)",
            "usage": {},
        }
        now = utc_now()
        step_id = f"{mission_id}:web-delivery:{version}"
        sequence = self.db.execute(
            "SELECT COALESCE(MAX(sequence),0)+1 FROM mission_steps WHERE mission_id=?",
            (mission_id,),
        ).fetchone()[0]
        self.db.execute(
            """INSERT INTO mission_steps
            (id,mission_id,sequence,title,status,result,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?)""",
            (step_id, mission_id, sequence, "ثبت پاسخ و تحویل خروجی ChatGPT Web",
             "completed", json.dumps(result, ensure_ascii=False), now, now),
        )
        self.db.execute(
            "UPDATE mission_runs SET status='completed',blocker='',updated_at=? WHERE id=?",
            (now, mission_id),
        )
        self.db.execute(
            "INSERT INTO mission_events(mission_id,event_type,detail,created_at) VALUES(?,?,?,?)",
            (mission_id, "mission.delivered_from_chatgpt_web",
             json.dumps(result, ensure_ascii=False), now),
        )
        self.db.commit()
        return result
