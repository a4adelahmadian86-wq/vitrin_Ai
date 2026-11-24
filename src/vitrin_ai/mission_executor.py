"""Owner-authorized Groq execution for public/anonymized missions only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .ai_provider import AIProviderError, GroqAIProvider
from .missions import MISSION_SCOPES, MissionManager, MissionError
from .store import utc_now


TASK_TYPES = {
    "business": "strategy",
    "private_messages": "classification",
    "channel_management": "strategy",
    "channel_content": "writing",
    "marketing": "strategy",
    "sales": "strategy",
    "customer_operations": "strategy",
    "projects": "project",
    "market_research": "research",
    "custom_project": "project",
}


class MissionExecutionError(RuntimeError):
    """Safe, user-readable failure for a blocked or failed mission run."""


class GroqMissionExecutor:
    """Execute a mission through Groq after a per-mission public-data confirmation.

    Local attachments are deliberately excluded. A mission with attachments must
    continue through the existing owner-mediated handoff until a separate,
    explicit attachment-classification/consent workflow exists.
    """

    def __init__(self, missions: MissionManager, provider: GroqAIProvider, output_root: Path):
        self.missions = missions
        self.provider = provider
        self.output_root = Path(output_root)

    def build_prompt(self, mission_id: str) -> str:
        """Return the exact outbound payload for owner review; never include attachments."""
        mission = self.missions.get(mission_id)
        if mission is None:
            raise MissionExecutionError("مأموریت پیدا نشد.")
        if mission["status"] != "waiting_for_executor":
            raise MissionExecutionError("این مأموریت در وضعیت آماده اجرای API نیست.")
        if mission["attachments"]:
            raise MissionExecutionError(
                "این مأموریت پیوست محلی دارد؛ برای جلوگیری از ارسال ناخواسته فایل‌ها، "
                "اجرای API مسدود است. از مسیر دستی مرورگر استفاده کن."
            )
        if TASK_TYPES.get(mission["scope"]) is None:
            raise MissionExecutionError("حوزه مأموریت برای اجرای API تعریف نشده است.")
        scope_label = MISSION_SCOPES.get(mission["scope"], mission["scope"])
        plan = "\\n".join(f"- {step}" for step in mission["plan"])
        return (
            "به‌عنوان عامل اجرایی Vitrin، این مأموریت را تا حد امکان واقعاً انجام بده. "
            "واقعیت، فرضیه و پیشنهاد را جدا کن؛ منبع، داده یا اقدام انجام‌نشده جعل نکن. "
            "اگر برای تحقیق زنده یا دسترسی خارجی ابزار نداری، محدودیت را دقیق اعلام کن. "
            "هیچ پیام، انتشار، تماس، خرید، پرداخت یا تعهد بیرونی انجام نده؛ فقط پیش‌نویس بساز. "
            "خروجی فارسی و کامل باشد و شامل خلاصه، اقدامات واقعاً انجام‌شده، خروجی‌ها، "
            "منابع/شواهد (در صورت وجود)، کنترل کیفیت، محدودیت‌ها و تصمیم‌های لازم از مالک باشد.\\n\\n"
            f"# مأموریت: {mission['title']}\\n"
            f"حوزه: {scope_label}\\n"
            f"شرح: {mission['brief'] or 'بررسی مستقل این حوزه بر اساس اطلاعات عمومی موجود'}\\n\\n"
            f"## برنامه اولیه\\n{plan}\\n\\n"
            "توجه: هیچ فایل پیوست یا داده خصوصی از رایانه ارسال نشده است. "
            "اگر اطلاعات کافی در متن وجود ندارد، کمبود را شفاف گزارش کن."
        )

    def execute(
        self, mission_id: str, *, approved_payload_sha256: str | None = None
    ) -> dict[str, Any]:
        if not approved_payload_sha256:
            raise MissionExecutionError(
                "ارسال مأموریت بدون تأیید هشِ متن کاملِ بازبینی‌شده مجاز نیست."
            )
        mission = self.missions.get(mission_id)
        if mission is None:
            raise MissionExecutionError("مأموریت پیدا نشد.")
        if mission["status"] != "waiting_for_executor":
            raise MissionExecutionError("این مأموریت در وضعیت آماده اجرای API نیست.")
        prompt = self.build_prompt(mission_id)
        actual_digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        if actual_digest != approved_payload_sha256:
            raise MissionExecutionError(
                "متن مأموریت پس از بازبینی تغییر کرده است؛ تأیید تازه لازم است."
            )
        if not self.provider.is_ready():
            raise MissionExecutionError(
                "اتصال Groq آماده نیست؛ چهار تأیید حریم خصوصی و کلید محلی باید ثبت شده باشند."
            )
        task_type = TASK_TYPES[mission["scope"]]
        try:
            response = self.provider.complete(
                task_type=task_type,
                prompt=prompt,
                data_class="public",
                max_tokens=8000,
            )
        except AIProviderError as exc:
            raise MissionExecutionError(str(exc)) from None
        except Exception:
            raise MissionExecutionError(
                "اجرای مأموریت ناموفق شد؛ جزئیات فنی یا محتوای درخواست ثبت/نمایش داده نشد."
            ) from None

        content = response.get("content")
        model = response.get("model")
        usage = response.get("usage") or {}
        if not isinstance(content, str) or not content.strip() or not isinstance(model, str):
            raise MissionExecutionError("پاسخ مدل ساختار معتبر نداشت؛ مأموریت تکمیل نشد.")

        folder = self.output_root / mission_id
        folder.mkdir(parents=True, exist_ok=True)
        version = 1 + len(list(folder.glob("delivery-v*.md")))
        target = folder / f"delivery-v{version}.md"
        header = (
            f"# {mission['title']}\n\n"
            f"- Mission: `{mission_id}`\n"
            f"- AI model: {model}\n"
            f"- Execution: Groq API; owner-confirmed public/anonymized text only\n"
            f"- Imported: {utc_now()}\n"
            "- Verification: AI-generated; claims and external sources require owner review\n\n---\n\n"
        )
        target.write_text(header + content.strip() + "\n", encoding="utf-8")
        result = {
            "artifact_path": str(target),
            "artifact_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "model": model,
            "usage": {
                "prompt_tokens": int(usage.get("prompt_tokens", 0) or 0),
                "completion_tokens": int(usage.get("completion_tokens", 0) or 0),
                "total_tokens": int(usage.get("total_tokens", 0) or 0),
            },
        }
        now = utc_now()
        sequence = self.missions.db.execute(
            "SELECT COALESCE(MAX(sequence),0)+1 FROM mission_steps WHERE mission_id=?",
            (mission_id,),
        ).fetchone()[0]
        step_id = f"{mission_id}:groq-delivery:{version}"
        self.missions.db.execute(
            """INSERT INTO mission_steps
            (id,mission_id,sequence,title,status,result,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?)""",
            (step_id, mission_id, sequence, "اجرای مأموریت با Groq و ثبت خروجی",
             "completed", json.dumps(result, ensure_ascii=False), now, now),
        )
        self.missions.db.execute(
            "UPDATE mission_runs SET status='completed',blocker='',updated_at=? WHERE id=?",
            (now, mission_id),
        )
        self.missions.db.execute(
            """INSERT INTO mission_events(mission_id,event_type,detail,created_at)
            VALUES(?,?,?,?)""",
            (mission_id, "mission.groq_api_delivered",
             json.dumps(result, ensure_ascii=False), now),
        )
        self.missions.db.commit()
        return result
