from __future__ import annotations

import hashlib
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from .ai_provider import AIProviderError
from .missions import MISSION_SCOPES, MissionError
from .store import Store, utc_now


class ExecutionError(RuntimeError):
    pass


class MissionExecutor:
    """Runs one internal-only mission using an explicitly authorized AI client.

    This executor never sends messages, publishes content, spends money, or
    controls a browser. Those capabilities require separate tested adapters
    and exact owner approval.
    """

    MAX_FILE_CHARS = 40_000
    MAX_TOTAL_CONTEXT = 100_000

    def __init__(self, store: Store, ai_client, output_root: Path):
        self.store = store
        self.db = store.db
        self.ai_client = ai_client
        self.output_root = Path(output_root)

    def _event(self, mission_id: str, event_type: str, detail: str = "") -> None:
        self.db.execute(
            "INSERT INTO mission_events(mission_id,event_type,detail,created_at) VALUES(?,?,?,?)",
            (mission_id, event_type, detail, utc_now()),
        )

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
        return "\\n".join(paragraphs)

    def _read_attachments(self, mission: dict[str, Any]) -> str:
        chunks: list[str] = []
        total = 0
        for item in mission["attachments"]:
            path = Path(item["stored_path"])
            if not path.is_file():
                raise ExecutionError(f"فایل مستندات پیدا نشد: {item['name']}")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != item["sha256"]:
                raise ExecutionError(f"محتوای فایل پس از ثبت تغییر کرده است: {item['name']}")
            suffix = path.suffix.lower()
            if suffix == ".docx":
                text = self._extract_docx(path)
            elif suffix in {".md", ".txt", ".csv", ".json", ".yaml", ".yml", ".xml", ".html"}:
                text = path.read_text(encoding="utf-8-sig")
            else:
                raise ExecutionError(
                    f"قالب فایل «{item['name']}» هنوز استخراج متن آزموده‌شده ندارد؛ "
                    "برای جلوگیری از نادیده‌گرفتن مستندات، اجرای پروژه متوقف شد."
                )
            text = text[:self.MAX_FILE_CHARS]
            total += len(text)
            if total > self.MAX_TOTAL_CONTEXT:
                raise ExecutionError("حجم متن مستندات از سقف امن پردازش این نسخه بیشتر است.")
            chunks.append(f"\n--- سند: {item['name']} ---\n{text}")
        return "\n".join(chunks)

    @staticmethod
    def _system_prompt(scope: str) -> str:
        label = MISSION_SCOPES[scope]
        return (
            "تو موتور اجرایی داخلی Vitrin AI هستی. فقط کارهای داخلی و قابل بازگشت انجام بده. "
            "هیچ پیام، ایمیل یا محتوایی را ارسال/منتشر نکن؛ هیچ خرید، پرداخت، تعهد مالی، "
            "تغییر حساب، حذف داده یا اقدام بیرونی انجام نده. اگر کاری به چنین اقدامی نیاز دارد، "
            "آن را به‌صورت پیش‌نویس آماده کن و صریحاً برای تأیید مالک علامت بزن. "
            "ادعا و منبع جعلی نساز؛ مجهولات را مشخص کن؛ معیارهای پذیرش و کنترل کیفیت را "
            "در خروجی بیاور. خروجی باید فارسی، ساختاریافته، کاربردی و قابل تحویل باشد. "
            f"حوزه مأموریت: {label}. "
            "ابتدا شرح و مستندات را تحلیل کن، سپس برنامه اجرایی واقع‌بینانه و خروجی نهایی "
            "قابل استفاده را در یک سند Markdown ارائه بده. اگر اطلاعات کافی نیست، فرض‌ها و "
            "موارد مسدودکننده را جدا کن و کارهای ممکن را انجام بده."
        )

    def run(self, mission_id: str) -> dict[str, Any]:
        row = self.db.execute("SELECT * FROM mission_runs WHERE id=?", (mission_id,)).fetchone()
        if row is None:
            raise MissionError("مأموریت پیدا نشد.")
        mission = dict(row)
        if mission["status"] != "waiting_for_executor":
            raise ExecutionError("این مأموریت در وضعیت قابل شروع نیست؛ اجرای تکراری مسدود شد.")
        changed = self.db.execute(
            "UPDATE mission_runs SET status='running',blocker='',updated_at=? "
            "WHERE id=? AND status='waiting_for_executor'",
            (utc_now(), mission_id),
        ).rowcount
        if changed != 1:
            raise ExecutionError("مأموریت توسط اجرای دیگری دریافت شده است.")
        self.db.execute(
            "UPDATE mission_steps SET status='planned',updated_at=? WHERE mission_id=? "
            "AND status='waiting_for_executor'",
            (utc_now(), mission_id),
        )
        delivery_step_id = f"{mission_id}:delivery"
        next_sequence = self.db.execute(
            "SELECT COALESCE(MAX(sequence),0)+1 FROM mission_steps WHERE mission_id=?",
            (mission_id,),
        ).fetchone()[0]
        self.db.execute(
            """INSERT INTO mission_steps
            (id,mission_id,sequence,title,status,result,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?)""",
            (delivery_step_id, mission_id, next_sequence, "تولید و ثبت خروجی داخلی",
             "running", "", utc_now(), utc_now()),
        )
        self._event(mission_id, "mission.execution_started", "تولید خروجی داخلی با مدل مجاز آغاز شد.")
        self.db.commit()

        try:
            mission["attachments"] = json.loads(mission.pop("attachments_json"))
            mission["plan"] = json.loads(mission.pop("plan_json"))
            documents = self._read_attachments(mission)
            prompt = (
                f"عنوان مأموریت: {mission['title']}\n"
                f"شرح و هدف: {mission['brief'] or 'اجرای مستقل حوزه بر اساس زمینه و شواهد موجود'}\n"
                f"برنامه اولیه: {json.dumps(mission['plan'], ensure_ascii=False)}\n"
                f"مستندات مالک: {documents or 'مستندی پیوست نشده است.'}\n\n"
                "یک خروجی واقعی و قابل تحویل تولید کن. برای تحقیق، فقط از شواهدی که در اختیار داری "
                "استفاده کن و منابع تأییدنشده را به‌عنوان واقعیت معرفی نکن. برای کارهایی که به "
                "دسترسی یا ابزار بیرونی نیاز دارند، پیش‌نویس/روش پیشنهادی ارائه بده و محدودیت را "
                "شفاف بنویس. در انتها بخش‌های «خروجی»، «کنترل کیفیت»، «فرض‌ها و محدودیت‌ها» و "
                "«موارد نیازمند تأیید مالک» را قرار بده."
            )
            response = self.ai_client.complete(
                [
                    {"role": "system", "content": self._system_prompt(mission["scope"])},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=8192,
                temperature=0.2,
            )
            artifact = response["text"].strip()
            if len(artifact) < 300:
                raise ExecutionError("پاسخ مدل برای تحویل معتبر و کافی نیست؛ مأموریت تکمیل اعلام نشد.")
            safe_title = re.sub(r"[^\\w\\-]+", "-", mission["title"], flags=re.UNICODE).strip("-")[:60] or "mission"
            folder = self.output_root / mission_id
            folder.mkdir(parents=True, exist_ok=True)
            version = 1 + len(list(folder.glob("delivery-v*.md")))
            target = folder / f"delivery-v{version}.md"
            header = (
                f"# {mission['title']}\n\n"
                f"- Mission: `{mission_id}`\n"
                f"- Scope: {MISSION_SCOPES[mission['scope']]}\n"
                f"- Model: {response.get('model', 'unknown')}\n"
                f"- Generated: {utc_now()}\n\n"
                "---\n\n"
            )
            target.write_text(header + artifact + "\n", encoding="utf-8")
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            result = {
                "artifact_path": str(target),
                "artifact_sha256": digest,
                "model": response.get("model", "unknown"),
                "usage": response.get("usage", {}),
            }
            self.db.execute(
                "UPDATE mission_runs SET status='completed',blocker='',updated_at=? WHERE id=?",
                (utc_now(), mission_id),
            )
            self.db.execute(
                "UPDATE mission_steps SET status='completed',result=?,updated_at=? WHERE id=?",
                (json.dumps(result, ensure_ascii=False), utc_now(), delivery_step_id),
            )
            self._event(mission_id, "mission.delivered", json.dumps(result, ensure_ascii=False))
            self.db.commit()
            return result
        except Exception as exc:
            message = str(exc)[:1200]
            self.db.execute(
                "UPDATE mission_runs SET status='failed',blocker=?,updated_at=? WHERE id=?",
                (message, utc_now(), mission_id),
            )
            self.db.execute(
                "UPDATE mission_steps SET status='failed',result=?,updated_at=? WHERE id=?",
                (message, utc_now(), delivery_step_id),
            )
            self._event(mission_id, "mission.execution_failed", message)
            self.db.commit()
            if isinstance(exc, (ExecutionError, AIProviderError, MissionError)):
                raise
            raise ExecutionError(message) from exc
