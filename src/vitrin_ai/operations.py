from __future__ import annotations

import csv
import json
import sqlite3
import unicodedata
import uuid
import hashlib
import hmac
from datetime import datetime
from pathlib import Path
from typing import Any

from .store import utc_now
from .browser import app_data_dir
from .media import MediaValidationError, validate_media_payload


class OperationsError(ValueError):
    """Raised when a business record violates a workflow or safety gate."""


_HYPOTHETICAL_SAMPLE_MARKERS = (
    "نمونه کار فرضی",
    "نمونه فرضی",
    "مثال فرضی",
    "سناریوی فرضی",
    "سناریو فرضی",
    "پروژه فرضی",
    "کیس فرضی",
    "دموی فرضی",
    "نمونه کار ساختگی",
    "نمونه ساختگی",
    "مثال ساختگی",
    "سناریوی ساختگی",
    "سناریو ساختگی",
    "پروژه ساختگی",
    "کیس ساختگی",
    "دموی ساختگی",
)
_HYPOTHETICAL_SAMPLE_DISCLOSURE = "این فعلا توسط کارفرما نبوده و خودمون فرضی ساختیم"


def _normalize_fa_disclosure_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value)
    normalized = normalized.replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    normalized = "".join(
        character for character in normalized
        if unicodedata.category(character) != "Mn"
    )
    return " ".join(normalized.split())


def validate_hypothetical_sample_disclosure(body: str, visual_brief: str = "") -> None:
    if not isinstance(body, str) or not isinstance(visual_brief, str):
        raise OperationsError("متن و بریف رسانه برای بررسی افشای نمونه فرضی باید معتبر باشند.")
    normalized_body = _normalize_fa_disclosure_text(body)
    combined_text = _normalize_fa_disclosure_text(f"{body} {visual_brief}")
    markers = tuple(_normalize_fa_disclosure_text(marker) for marker in _HYPOTHETICAL_SAMPLE_MARKERS)
    if any(marker in combined_text for marker in markers):
        disclosure = _normalize_fa_disclosure_text(_HYPOTHETICAL_SAMPLE_DISCLOSURE)
        if disclosure not in normalized_body:
            raise OperationsError(
                "نمونه‌کار یا سناریوی فرضی در متن یا بریف رسانه تشخیص داده شد؛ "
                "متن پست باید عیناً شامل عبارت «این فعلا توسط کارفرما نبوده و خودمون فرضی ساختیم» باشد."
            )


class BusinessOperations:
    """Local-first business records; this module never sends external messages."""

    REQUIRED_TEST_SCENARIOS = {"normal", "incomplete", "edge"}

    def __init__(self, store):
        self.store = store
        self.db: sqlite3.Connection = store.db
        self._schema()

    def _schema(self) -> None:
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS market_evidence (
            id TEXT PRIMARY KEY, segment_hint TEXT NOT NULL DEFAULT '',
            problem TEXT NOT NULL, claim TEXT NOT NULL, source_url TEXT NOT NULL,
            source_type TEXT NOT NULL DEFAULT 'public', observed_at TEXT NOT NULL,
            confidence REAL NOT NULL CHECK(confidence >= 0 AND confidence <= 1),
            notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS customer_segments (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, problem TEXT NOT NULL,
            urgency TEXT NOT NULL DEFAULT '', access_notes TEXT NOT NULL DEFAULT '',
            payment_signals TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'candidate'
                CHECK(status IN ('candidate','shortlisted','selected','rejected')),
            decision_note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS service_offers (
            id TEXT PRIMARY KEY, title TEXT NOT NULL,
            segment_id TEXT REFERENCES customer_segments(id),
            customer_outcome TEXT NOT NULL, scope TEXT NOT NULL,
            exclusions TEXT NOT NULL DEFAULT '', cost_notes TEXT NOT NULL DEFAULT '',
            sensitive INTEGER NOT NULL DEFAULT 0 CHECK(sensitive IN (0,1)),
            capability_status TEXT NOT NULL DEFAULT 'untested'
                CHECK(capability_status IN ('untested','testing','passed','failed')),
            owner_approved INTEGER NOT NULL DEFAULT 0 CHECK(owner_approved IN (0,1)),
            status TEXT NOT NULL DEFAULT 'candidate'
                CHECK(status IN ('candidate','ready','paused','retired')),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS capability_tests (
            id TEXT PRIMARY KEY, offer_id TEXT NOT NULL REFERENCES service_offers(id),
            scenario TEXT NOT NULL CHECK(scenario IN ('normal','incomplete','edge','custom')),
            expected_result TEXT NOT NULL, actual_result TEXT NOT NULL,
            outcome TEXT NOT NULL CHECK(outcome IN ('pass','fail','blocked')),
            independent_review INTEGER NOT NULL DEFAULT 0 CHECK(independent_review IN (0,1)),
            evidence_ref TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS leads (
            id TEXT PRIMARY KEY, source TEXT NOT NULL, customer_label TEXT NOT NULL DEFAULT '',
            need_summary TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'new'
                CHECK(status IN ('new','qualified','unqualified','converted')),
            notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS orders (
            id TEXT PRIMARY KEY, lead_id TEXT NOT NULL REFERENCES leads(id),
            offer_id TEXT NOT NULL REFERENCES service_offers(id),
            request_summary TEXT NOT NULL, assessment TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'pending_assessment'
                CHECK(status IN ('pending_assessment','declined','qualified','customer_accepted','cancelled')),
            acceptance_evidence TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS proposals (
            id TEXT PRIMARY KEY, order_id TEXT NOT NULL REFERENCES orders(id),
            version INTEGER NOT NULL, amount_minor INTEGER NOT NULL CHECK(amount_minor >= 0),
            currency TEXT NOT NULL, scope TEXT NOT NULL, delivery_window TEXT NOT NULL,
            assumptions TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft'
                CHECK(status IN ('draft','ready','withdrawn')),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            UNIQUE(order_id, version)
        );
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY, order_id TEXT NOT NULL UNIQUE REFERENCES orders(id),
            title TEXT NOT NULL, scope TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'planned'
                CHECK(status IN ('planned','in_progress','qa_pending','blocked','qa_passed','closed')),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS project_tasks (
            id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
            title TEXT NOT NULL, details TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'queued'
                CHECK(status IN ('queued','running','done','blocked')),
            output_ref TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS content_drafts (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL,
            channel TEXT NOT NULL DEFAULT 'eitaa',
            sources_json TEXT NOT NULL DEFAULT '[]',
            visual_brief TEXT NOT NULL DEFAULT '',
            claim_review_required INTEGER NOT NULL DEFAULT 0 CHECK(claim_review_required IN (0,1)),
            claim_review_sha256 TEXT NOT NULL DEFAULT '',
            qa_status TEXT NOT NULL DEFAULT 'draft'
                CHECK(qa_status IN ('draft','needs_review','passed','blocked')),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS content_assets (
            id TEXT PRIMARY KEY,
            content_id TEXT NOT NULL REFERENCES content_drafts(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            stored_path TEXT NOT NULL,
            mime_type TEXT NOT NULL,
            size_bytes INTEGER NOT NULL CHECK(size_bytes > 0),
            sha256 TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS content_qa_reviews (
            id TEXT PRIMARY KEY,
            content_id TEXT NOT NULL REFERENCES content_drafts(id),
            checks_json TEXT NOT NULL,
            result TEXT NOT NULL CHECK(result IN ('passed','blocked')),
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS content_draft_revisions (
            id TEXT PRIMARY KEY,
            content_id TEXT NOT NULL REFERENCES content_drafts(id),
            revision_no INTEGER NOT NULL CHECK(revision_no > 0),
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            body_sha256 TEXT NOT NULL,
            visual_brief TEXT NOT NULL DEFAULT '',
            sources_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            UNIQUE(content_id, revision_no)
        );
        CREATE TABLE IF NOT EXISTS content_calendar (
            id TEXT PRIMARY KEY,
            content_id TEXT NOT NULL REFERENCES content_drafts(id),
            scheduled_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'planned'
                CHECK(status IN ('planned','cancelled','published')),
            owner_approved INTEGER NOT NULL CHECK(owner_approved IN (0,1)),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_content_calendar_schedule
            ON content_calendar(status, scheduled_at);
        CREATE TABLE IF NOT EXISTS qa_reports (
            id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
            version TEXT NOT NULL, criteria_json TEXT NOT NULL,
            result TEXT NOT NULL CHECK(result IN ('pass','fail')),
            notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS kpi_snapshots (
            id TEXT PRIMARY KEY, period_start TEXT NOT NULL, period_end TEXT NOT NULL,
            audience INTEGER NOT NULL DEFAULT 0 CHECK(audience >= 0),
            leads INTEGER NOT NULL DEFAULT 0 CHECK(leads >= 0),
            qualified_leads INTEGER NOT NULL DEFAULT 0 CHECK(qualified_leads >= 0),
            orders INTEGER NOT NULL DEFAULT 0 CHECK(orders >= 0),
            revenue_minor INTEGER NOT NULL DEFAULT 0 CHECK(revenue_minor >= 0),
            cost_minor INTEGER NOT NULL DEFAULT 0 CHECK(cost_minor >= 0),
            deliveries INTEGER NOT NULL DEFAULT 0 CHECK(deliveries >= 0),
            accepted_deliveries INTEGER NOT NULL DEFAULT 0 CHECK(accepted_deliveries >= 0),
            notes TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
            CHECK(period_end >= period_start),
            CHECK(qualified_leads <= leads),
            CHECK(accepted_deliveries <= deliveries)
        );
        """)
        columns = {row["name"] for row in self.db.execute("PRAGMA table_info(service_offers)")}
        draft_columns = {
            row["name"] for row in self.db.execute("PRAGMA table_info(content_drafts)")
        }
        if "visual_brief" not in draft_columns:
            self.db.execute(
                "ALTER TABLE content_drafts ADD COLUMN visual_brief TEXT NOT NULL DEFAULT ''"
            )
        if "claim_review_required" not in draft_columns:
            self.db.execute(
                "ALTER TABLE content_drafts ADD COLUMN claim_review_required INTEGER NOT NULL DEFAULT 0"
            )
        if "claim_review_sha256" not in draft_columns:
            self.db.execute(
                "ALTER TABLE content_drafts ADD COLUMN claim_review_sha256 TEXT NOT NULL DEFAULT ''"
            )
        revision_columns = {
            row["name"] for row in self.db.execute("PRAGMA table_info(content_draft_revisions)")
        }
        if "visual_brief" not in revision_columns:
            self.db.execute(
                "ALTER TABLE content_draft_revisions ADD COLUMN visual_brief TEXT NOT NULL DEFAULT ''"
            )

        if "owner_approved" not in columns:
            self.db.execute(
                "ALTER TABLE service_offers ADD COLUMN owner_approved INTEGER NOT NULL DEFAULT 0"
            )
        calendar_columns = {
            row["name"] for row in self.db.execute("PRAGMA table_info(content_calendar)")
        }
        calendar_migrations = {
            "publication_state": "TEXT NOT NULL DEFAULT 'internal'",
            "destination": "TEXT NOT NULL DEFAULT ''",
            "approved_body_sha256": "TEXT NOT NULL DEFAULT ''",
            "attachments_json": "TEXT NOT NULL DEFAULT '[]'",
            "attempted_at": "TEXT NOT NULL DEFAULT ''",
            "published_message_id": "TEXT NOT NULL DEFAULT ''",
            "published_chat_id": "TEXT NOT NULL DEFAULT ''",
            "published_chat_username": "TEXT NOT NULL DEFAULT ''",
            "publication_error": "TEXT NOT NULL DEFAULT ''",
        }
        for column, declaration in calendar_migrations.items():
            if column not in calendar_columns:
                self.db.execute(
                    f"ALTER TABLE content_calendar ADD COLUMN {column} {declaration}"
                )
        self.db.commit()

    def _event(self, event: str, entity_id: str, detail: str = "") -> None:
        self.store._event(event, entity_id, detail)
        self.db.commit()

    @staticmethod
    def _required(value: str, label: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise OperationsError(f"{label} نباید خالی باشد.")
        return value.strip()


    CHANNEL_PROFILE_FIELDS = (
        "channel_name", "channel_description", "public_channel_username", "audience", "brand_voice", "content_pillars",
        "forbidden_topics", "default_cta", "format_preferences",
    )
    CHANNEL_PROFILE_LABELS = {
        "channel_name": "نام و موضوع کانال",
        "channel_description": "معرفی فعلی کانال (متن درباره/بیو)",
        "public_channel_username": "شناسه عمومی کانال در ایتا (اختیاری)",
        "audience": "مخاطبان هدف",
        "brand_voice": "لحن و شخصیت برند",
        "content_pillars": "ستون‌ها و موضوعات اصلی محتوا",
        "forbidden_topics": "موضوعات، ادعاها و عبارت‌های ممنوع",
        "default_cta": "فراخوان اقدام پیش‌فرض",
        "format_preferences": "قالب‌ها، طول و ترجیحات انتشار",
    }

    def get_channel_profile(self) -> dict[str, str]:
        legacy_defaults = {
            "channel_name": "ویترین خلاق",
            "channel_description": "",
            "public_channel_username": "vitrin_Ai",
            "audience": (
                "اولویت جذب مشتریان دارای نیاز و توان پرداخت؛ صاحبان کسب‌وکار و مدیران "
                "مخاطب اصلی‌اند؛ علاقه‌مندان AI، دانشجویان و کاربران عمومی نیز مخاطبان بالقوه‌اند."
            ),
            "brand_voice": (
                "صمیمی، محاوره‌ای و آموزشی؛ در عین حال متخصص و قابل اعتماد، خلاق و جذاب، "
                "با طنز ملایم متناسب با موضوع. نزدیک به سبک اکسلی‌ها از نظر صمیمیت و آموزش، "
                "اما با هویت مستقل ویترین و بدون نام شخصی."
            ),
            "content_pillars": (
                "هوش مصنوعی و ابزارهای جدید؛ خدمات قابل سفارش؛ نمونه‌کار واقعی؛ "
                "نمونه‌های فرضی فقط با برچسب روشن؛ محصولات دیجیتال قابل‌فروش؛ "
                "آموزش و ترفند کاربردی؛ اخبار مهم AI؛ ایده‌های درآمدزایی و کاربرد AI در کسب‌وکار."
            ),
            "forbidden_topics": (
                "تبلیغات اغراق‌آمیز و وعده درآمد تضمینی؛ مطالب سیاسی و حاشیه‌ای؛ "
                "ابزارهای مشکوک یا ناامن؛ کپی بدون رعایت حقوق اثر؛ ادعاهای مهم بدون راستی‌آزمایی؛ "
                "معرفی قابلیت آزمایش‌نشده به‌عنوان قطعی."
            ),
            "default_cta": "",
            "format_preferences": "",
        }
        defaults = dict(legacy_defaults)
        defaults["audience"] = (
            "بازار هدف اصلی ایران؛ اولویت جذب مشتریان دارای نیاز و توان پرداخت؛ "
            "صاحبان کسب‌وکار و مدیران مخاطب اصلی‌اند؛ علاقه‌مندان AI، دانشجویان و کاربران عمومی نیز مخاطبان بالقوه‌اند."
        )
        defaults["brand_voice"] = (
            "صمیمی، محاوره‌ای و آموزشی، نزدیک به سبک اکسلی‌ها؛ در عین حال متخصص و قابل اعتماد، "
            "خلاق و جذاب، با طنز ملایم متناسب با موضوع؛ برند مستقل ویترین و بدون نام شخصی. "
            "کاراکتر ثابت جذاب مطلوب است، اما تا زمان تعیین مشخصات و تأیید مالک، کاراکتر رسمی جدید نساز."
        )
        defaults["content_pillars"] = (
            "هوش مصنوعی و ابزارهای جدید؛ خدمات قابل سفارش؛ نمونه‌کار واقعی؛ "
            "نمونه‌های فرضی فقط با افشای دقیق عبارت «این فعلاً توسط کارفرما نبوده و خودمون فرضی ساختیم»؛ "
            "محصولات دیجیتال قابل‌فروش؛ آموزش و ترفند کاربردی؛ اخبار مهم AI؛ "
            "ایده‌های درآمدزایی و کاربرد AI در کسب‌وکار."
        )
        defaults["forbidden_topics"] = (
            "تبلیغات اغراق‌آمیز و وعده درآمد تضمینی؛ مطالب سیاسی و حاشیه‌ای؛ "
            "ابزارهای مشکوک یا ناامن؛ کپی بدون رعایت حقوق اثر؛ ادعاهای مهم بدون راستی‌آزمایی؛ "
            "معرفی قابلیت آزمایش‌نشده به‌عنوان قطعی؛ جا زدن نمونه فرضی به‌عنوان پروژه مشتری یا کارفرمای واقعی."
        )
        defaults["format_preferences"] = (
            "برای جذب مشتری، ترکیبی از این ساختارها به‌کار برود: نمایش نتیجه/نمونه‌کار؛ "
            "مسئله مشتری ← راه‌حل AI؛ نمونه رایگان قابل دانلود؛ مقایسه روش سنتی با AI؛ "
            "همراه با آموزش‌ها و ترفندهای کاربردی. کاراکتر ثابت جذاب مطلوب است؛ "
            "طراحی و مشخصات آن هنوز تعیین و تأیید نشده است."
        )
        raw = self.store.get_setting("channel_profile", "")
        if not raw:
            return defaults
        try:
            value = json.loads(raw)
        except (TypeError, ValueError):
            return defaults
        if not isinstance(value, dict):
            return defaults
        stored = {
            key: value.get(key, "") if isinstance(value.get(key, ""), str) else ""
            for key in self.CHANNEL_PROFILE_FIELDS
        }
        # Upgrade only untouched legacy defaults. Preserve any owner-customized field.
        for key in ("audience", "brand_voice", "content_pillars", "forbidden_topics"):
            if stored[key] == legacy_defaults[key]:
                stored[key] = defaults[key]
        legacy_core = ("audience", "brand_voice", "content_pillars", "forbidden_topics")
        if (
            all(value.get(key, "") == legacy_defaults[key] for key in legacy_core)
            and stored["format_preferences"] == ""
        ):
            stored["format_preferences"] = defaults["format_preferences"]
        return stored

    def save_channel_profile(self, profile: dict[str, str]) -> None:
        if not isinstance(profile, dict) or set(profile) != set(self.CHANNEL_PROFILE_FIELDS):
            raise OperationsError("مشخصات کانال باید همه فیلدهای تعریف‌شده را داشته باشد.")
        normalized = {}
        for key in self.CHANNEL_PROFILE_FIELDS:
            value = profile[key]
            if not isinstance(value, str):
                raise OperationsError("همه مشخصات کانال باید متن باشند.")
            if key == "public_channel_username":
                if value != value.strip():
                    raise OperationsError("شناسه عمومی کانال نباید فاصله ابتدا یا انتها داشته باشد.")
                if value:
                    from .eitaa_public import PublicChannelError, PublicEitaaChannelReader
                    try:
                        value = PublicEitaaChannelReader.validate_username(value)
                    except PublicChannelError as exc:
                        raise OperationsError(str(exc)) from exc
            else:
                value = value.strip()
            if len(value) > 2500:
                raise OperationsError("طول یکی از فیلدهای مشخصات کانال بیش از حد مجاز است.")
            normalized[key] = value
        if sum(len(value) for value in normalized.values()) > 9000:
            raise OperationsError("حجم کلی مشخصات کانال بیش از حد مجاز است.")
        self.store.set_setting(
            "channel_profile", json.dumps(normalized, ensure_ascii=False, sort_keys=True)
        )
        self._event(
            "channel_profile.updated", "channel_profile",
            json.dumps({"filled_fields": [key for key, value in normalized.items() if value]},
                       ensure_ascii=False),
        )

    def channel_profile_brief(self) -> str:
        profile = self.get_channel_profile()
        lines = [
            f"{self.CHANNEL_PROFILE_LABELS[key]}: {profile[key]}"
            for key in self.CHANNEL_PROFILE_FIELDS if profile[key]
        ]
        if not lines:
            return ""
        return (
            "پروفایل تأییدشده کانال و راهنمای ثابت تولید محتوا (در تمام مراحل رعایت شود):\n"
            + "\n".join(f"- {line}" for line in lines)
            + "\n\nاین مشخصات، مرجع لحن و مخاطب‌اند؛ اگر درخواست جاری با آن تعارض دارد، "
              "تعارض را صریح اعلام کن و ادعای تأییدنشده نساز."
        )


    def import_market_evidence_csv(
        self, path: Path, *, version: str = "0.3", force: bool = False
    ) -> int:
        """Atomically import the versioned W02 CSV; reject partial or malformed datasets."""
        path = Path(path)
        if not path.is_file():
            raise OperationsError("فایل مرجع شواهد W02 پیدا نشد.")
        if not force and self.store.get_setting("w02_evidence_version", "") == version:
            return 0
        required = {
            "evidence_id", "date_observed", "market", "customer_group", "problem",
            "source_name", "source_url", "source_type", "evidence_summary",
            "signal_type", "payment_signal", "competitor_or_alternative",
            "confidence", "limitations", "follow_up",
        }
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            missing = required - set(reader.fieldnames or [])
            if missing:
                raise OperationsError(
                    "ستون‌های لازم در CSV شواهد W02 وجود ندارند: " + ", ".join(sorted(missing))
                )
            rows = list(reader)
        if not rows:
            raise OperationsError("فایل W02 هیچ رکوردی ندارد.")
        seen_ids: set[str] = set()
        for line_number, row in enumerate(rows, start=2):
            evidence_id = (row.get("evidence_id") or "").strip()
            source_url = (row.get("source_url") or "").strip()
            problem = (row.get("problem") or "").strip()
            observed_at = (row.get("date_observed") or "").strip()
            if not evidence_id.startswith("E-") or evidence_id in seen_ids:
                raise OperationsError(f"شناسه شواهد در ردیف {line_number} خالی، نامعتبر یا تکراری است.")
            if not problem or not observed_at:
                raise OperationsError(f"مسئله یا تاریخ مشاهده در ردیف {line_number} خالی است.")
            if not source_url.startswith(("https://", "http://")):
                raise OperationsError(f"نشانی منبع در ردیف {line_number} معتبر نیست.")
            seen_ids.add(evidence_id)

        now = utc_now()
        try:
            for row in rows:
                evidence_id = row["evidence_id"].strip()
                confidence_text = (row.get("confidence") or "").strip()
                if any(token in confidence_text for token in ("زیاد", "بالا")):
                    confidence = 0.85
                elif "متوسط" in confidence_text:
                    confidence = 0.65
                elif any(token in confidence_text for token in ("کم", "پایین")):
                    confidence = 0.35
                else:
                    confidence = 0.5
                problem = row["problem"].strip()
                claim = (row.get("evidence_summary") or row.get("signal_type") or "").strip()
                notes = "\\n".join(
                    f"{label}: {(row.get(key) or '').strip()}"
                    for key, label in (
                        ("market", "بازار"),
                        ("source_name", "نام منبع"),
                        ("signal_type", "نوع سیگنال"),
                        ("payment_signal", "نشانه پرداخت"),
                        ("competitor_or_alternative", "رقیب/جایگزین"),
                        ("limitations", "محدودیت"),
                        ("follow_up", "پیگیری"),
                        ("confidence", "اطمینان منبع"),
                    )
                    if (row.get(key) or "").strip()
                )
                self.db.execute(
                    """INSERT INTO market_evidence
                       (id,segment_hint,problem,claim,source_url,source_type,
                        observed_at,confidence,notes,created_at)
                       VALUES(?,?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(id) DO UPDATE SET
                         segment_hint=excluded.segment_hint,
                         problem=excluded.problem,
                         claim=excluded.claim,
                         source_url=excluded.source_url,
                         source_type=excluded.source_type,
                         observed_at=excluded.observed_at,
                         confidence=excluded.confidence,
                         notes=excluded.notes""",
                    (
                        evidence_id, (row.get("customer_group") or "").strip(),
                        problem, claim or problem, row["source_url"].strip(),
                        (row.get("source_type") or "public").strip(),
                        row["date_observed"].strip(), confidence, notes, now,
                    ),
                )
            self.db.execute(
                """INSERT INTO settings(key,value,updated_at) VALUES(?,?,?)
                   ON CONFLICT(key) DO UPDATE SET
                     value=excluded.value, updated_at=excluded.updated_at""",
                ("w02_evidence_version", version, now),
            )
            self.store._event(
                "market_evidence.w02_imported", "W02",
                f"version={version}; rows={len(rows)}",
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        return len(rows)

    def add_market_evidence(self, *, problem: str, claim: str, source_url: str,
                            observed_at: str, confidence: float,
                            segment_hint: str = "", source_type: str = "public",
                            notes: str = "") -> str:
        problem = self._required(problem, "مسئله")
        claim = self._required(claim, "ادعای شواهد")
        source_url = self._required(source_url, "نشانی منبع")
        observed_at = self._required(observed_at, "تاریخ مشاهده")
        if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
            raise OperationsError("اطمینان باید عددی بین صفر و یک باشد.")
        if not source_url.startswith(("https://", "http://")):
            raise OperationsError("منبع بازار باید نشانی HTTP یا HTTPS قابل ردیابی داشته باشد.")
        evidence_id = str(uuid.uuid4())
        self.db.execute(
            """INSERT INTO market_evidence
            (id,segment_hint,problem,claim,source_url,source_type,observed_at,confidence,notes,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (evidence_id, segment_hint.strip(), problem, claim, source_url,
             source_type.strip(), observed_at, confidence, notes.strip(), utc_now()),
        )
        self._event("market_evidence.created", evidence_id, source_url)
        return evidence_id

    def create_segment(self, *, name: str, problem: str, urgency: str = "",
                       access_notes: str = "", payment_signals: str = "") -> str:
        segment_id = str(uuid.uuid4())
        now = utc_now()
        self.db.execute(
            """INSERT INTO customer_segments
            (id,name,problem,urgency,access_notes,payment_signals,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?)""",
            (segment_id, self._required(name, "نام بخش مشتری"),
             self._required(problem, "مسئله مشتری"), urgency.strip(),
             access_notes.strip(), payment_signals.strip(), now, now),
        )
        self._event("customer_segment.created", segment_id, name.strip())
        return segment_id

    def decide_segment(self, segment_id: str, *, decision: str,
                       owner_confirmed: bool = False, note: str = "") -> None:
        if decision not in {"shortlisted", "selected", "rejected"}:
            raise OperationsError("تصمیم بخش مشتری نامعتبر است.")
        if decision in {"selected", "rejected"} and not owner_confirmed:
            raise OperationsError("انتخاب یا رد نهایی بخش مشتری به تصمیم صریح مالک نیاز دارد.")
        row = self.db.execute("SELECT id FROM customer_segments WHERE id=?", (segment_id,)).fetchone()
        if not row:
            raise OperationsError("بخش مشتری وجود ندارد.")
        self.db.execute(
            "UPDATE customer_segments SET status=?,decision_note=?,updated_at=? WHERE id=?",
            (decision, note.strip(), utc_now(), segment_id),
        )
        self._event("customer_segment.decision", segment_id, decision)

    def create_offer(self, *, title: str, customer_outcome: str, scope: str,
                     segment_id: str | None = None, exclusions: str = "",
                     cost_notes: str = "", sensitive: bool = False) -> str:
        if segment_id and not self.db.execute(
            "SELECT 1 FROM customer_segments WHERE id=?", (segment_id,)
        ).fetchone():
            raise OperationsError("بخش مشتری انتخاب‌شده وجود ندارد.")
        offer_id = str(uuid.uuid4())
        now = utc_now()
        self.db.execute(
            """INSERT INTO service_offers
            (id,title,segment_id,customer_outcome,scope,exclusions,cost_notes,sensitive,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (offer_id, self._required(title, "عنوان خدمت"),
             segment_id, self._required(customer_outcome, "نتیجه مشتری"),
             self._required(scope, "دامنه خدمت"), exclusions.strip(),
             cost_notes.strip(), int(sensitive), now, now),
        )
        self._event("service_offer.created", offer_id, title.strip())
        return offer_id

    def add_capability_test(self, *, offer_id: str, scenario: str,
                            expected_result: str, actual_result: str,
                            outcome: str, evidence_ref: str,
                            independent_review: bool = False) -> str:
        if scenario not in {"normal", "incomplete", "edge", "custom"}:
            raise OperationsError("نوع سناریوی آزمون نامعتبر است.")
        if outcome not in {"pass", "fail", "blocked"}:
            raise OperationsError("نتیجه آزمون نامعتبر است.")
        offer = self.db.execute(
            "SELECT sensitive,owner_approved FROM service_offers WHERE id=?", (offer_id,)
        ).fetchone()
        if not offer:
            raise OperationsError("خدمت موردنظر وجود ندارد.")
        test_id = str(uuid.uuid4())
        self.db.execute(
            """INSERT INTO capability_tests
            (id,offer_id,scenario,expected_result,actual_result,outcome,independent_review,evidence_ref,created_at)
            VALUES(?,?,?,?,?,?,?,?,?)""",
            (test_id, offer_id, scenario,
             self._required(expected_result, "نتیجه مورد انتظار"),
             self._required(actual_result, "نتیجه واقعی"), outcome,
             int(independent_review), self._required(evidence_ref, "مرجع شواهد"), utc_now()),
        )
        rows = self.db.execute(
            """SELECT scenario,outcome,independent_review FROM capability_tests
            WHERE offer_id=? ORDER BY created_at DESC""", (offer_id,)
        ).fetchall()
        # Keep every attempt as evidence, but evaluate the latest result per scenario.
        latest_by_scenario = {}
        for row in rows:
            latest_by_scenario.setdefault(row["scenario"], row)
        scenarios_passed = {
            scenario for scenario, row in latest_by_scenario.items()
            if row["outcome"] == "pass"
        }
        has_failure = any(row["outcome"] != "pass" for row in latest_by_scenario.values())
        independent_ok = (
            not offer["sensitive"]
            or all(latest_by_scenario[s]["independent_review"]
                   for s in self.REQUIRED_TEST_SCENARIOS
                   if s in latest_by_scenario)
        )
        if has_failure:
            capability_status = "failed"
        elif self.REQUIRED_TEST_SCENARIOS.issubset(scenarios_passed) and independent_ok:
            capability_status = "passed"
        else:
            capability_status = "testing"
        self.db.execute(
            "UPDATE service_offers SET capability_status=?,status=?,updated_at=? WHERE id=?",
            (capability_status,
             "ready" if capability_status == "passed" and offer["owner_approved"] else "candidate",
             utc_now(), offer_id),
        )
        self._event("capability_test.recorded", test_id, f"{offer_id}:{scenario}:{outcome}")
        return test_id

    def approve_offer(self, offer_id: str, *, owner_confirmed: bool) -> None:
        if not owner_confirmed:
            raise OperationsError("فعال‌سازی خدمت نیازمند تصمیم صریح مالک است.")
        row = self.db.execute(
            """SELECT s.capability_status,s.segment_id,g.status AS segment_status
            FROM service_offers s LEFT JOIN customer_segments g ON g.id=s.segment_id
            WHERE s.id=?""", (offer_id,)
        ).fetchone()
        if not row:
            raise OperationsError("خدمت پیشنهادی وجود ندارد.")
        if row["capability_status"] != "passed":
            raise OperationsError("خدمت تا قبولی آزمون‌های توان قابل فعال‌سازی نیست.")
        if row["segment_id"] and row["segment_status"] != "selected":
            raise OperationsError("ابتدا بخش مشتری باید به‌صورت داخلی توسط مالک انتخاب شود.")
        self.db.execute(
            "UPDATE service_offers SET owner_approved=1,status='ready',updated_at=? WHERE id=?",
            (utc_now(), offer_id),
        )
        self._event("service_offer.owner_approved", offer_id, "ready")

    def create_lead(self, *, source: str, need_summary: str,
                    customer_label: str = "", notes: str = "") -> str:
        lead_id = str(uuid.uuid4())
        now = utc_now()
        self.db.execute(
            """INSERT INTO leads(id,source,customer_label,need_summary,notes,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?)""",
            (lead_id, self._required(source, "منبع سرنخ"),
             customer_label.strip(), self._required(need_summary, "نیاز مشتری"),
             notes.strip(), now, now),
        )
        self._event("lead.created", lead_id, source.strip())
        return lead_id

    def create_order(self, *, lead_id: str, offer_id: str, request_summary: str) -> str:
        if not self.db.execute("SELECT 1 FROM leads WHERE id=?", (lead_id,)).fetchone():
            raise OperationsError("سرنخ موردنظر وجود ندارد.")
        if not self.db.execute("SELECT 1 FROM service_offers WHERE id=?", (offer_id,)).fetchone():
            raise OperationsError("خدمت موردنظر وجود ندارد.")
        order_id = str(uuid.uuid4())
        now = utc_now()
        self.db.execute(
            """INSERT INTO orders(id,lead_id,offer_id,request_summary,created_at,updated_at)
            VALUES(?,?,?,?,?,?)""",
            (order_id, lead_id, offer_id,
             self._required(request_summary, "شرح درخواست"), now, now),
        )
        self._event("order.created", order_id, offer_id)
        return order_id

    def assess_order(self, order_id: str, *, decision: str, reason: str) -> None:
        if decision not in {"qualified", "declined"}:
            raise OperationsError("تصمیم ارزیابی سفارش نامعتبر است.")
        row = self.db.execute(
            """SELECT o.status, s.capability_status, s.owner_approved, s.status AS offer_status
            FROM orders o JOIN service_offers s ON s.id=o.offer_id WHERE o.id=?""", (order_id,)
        ).fetchone()
        if not row or row["status"] != "pending_assessment":
            raise OperationsError("سفارش در وضعیت ارزیابی نیست.")
        if decision == "qualified" and (
            row["capability_status"] != "passed"
            or not row["owner_approved"]
            or row["offer_status"] != "ready"
        ):
            raise OperationsError("سفارش فقط برای خدمتی قابل تأیید است که آزمون توان را گذرانده و مالک آن را فعال کرده باشد.")
        self.db.execute(
            "UPDATE orders SET status=?,assessment=?,updated_at=? WHERE id=?",
            (decision, self._required(reason, "دلیل ارزیابی"), utc_now(), order_id),
        )
        lead_id = self.db.execute(
            "SELECT lead_id FROM orders WHERE id=?", (order_id,)
        ).fetchone()["lead_id"]
        self.db.execute(
            "UPDATE leads SET status=?,updated_at=? WHERE id=?",
            ("qualified" if decision == "qualified" else "unqualified", utc_now(), lead_id),
        )
        self._event(f"order.{decision}", order_id, reason.strip())

    def create_proposal(self, *, order_id: str, amount_minor: int, currency: str,
                        scope: str, delivery_window: str, assumptions: str = "") -> str:
        order = self.db.execute(
            "SELECT status FROM orders WHERE id=?", (order_id,)
        ).fetchone()
        if not order or order["status"] != "qualified":
            raise OperationsError("پیشنهاد فقط برای سفارش ارزیابی‌شده قابل تهیه است.")
        if not isinstance(amount_minor, int) or amount_minor < 0:
            raise OperationsError("مبلغ باید عدد صحیح نامنفی در کوچک‌ترین واحد پول باشد.")
        version = self.db.execute(
            "SELECT COALESCE(MAX(version),0)+1 FROM proposals WHERE order_id=?",
            (order_id,),
        ).fetchone()[0]
        proposal_id = str(uuid.uuid4())
        now = utc_now()
        self.db.execute(
            """INSERT INTO proposals
            (id,order_id,version,amount_minor,currency,scope,delivery_window,assumptions,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (proposal_id, order_id, version, amount_minor,
             self._required(currency, "واحد پول"),
             self._required(scope, "دامنه پیشنهاد"),
             self._required(delivery_window, "زمان تحویل"),
             assumptions.strip(), now, now),
        )
        self._event("proposal.drafted", proposal_id, f"{order_id}:v{version}")
        return proposal_id

    def set_proposal_ready(self, proposal_id: str) -> None:
        row = self.db.execute(
            "SELECT status FROM proposals WHERE id=?", (proposal_id,)
        ).fetchone()
        if not row or row["status"] != "draft":
            raise OperationsError("فقط پیش‌نویس پیشنهاد قابل آماده‌سازی است.")
        self.db.execute(
            "UPDATE proposals SET status='ready',updated_at=? WHERE id=?",
            (utc_now(), proposal_id),
        )
        self._event("proposal.ready", proposal_id)

    def record_customer_acceptance(self, order_id: str, evidence_ref: str) -> None:
        row = self.db.execute(
            """SELECT o.status, p.status AS proposal_status FROM orders o
            JOIN proposals p ON p.order_id=o.id WHERE o.id=?
            ORDER BY p.version DESC LIMIT 1""", (order_id,)
        ).fetchone()
        if not row or row["status"] != "qualified" or row["proposal_status"] != "ready":
            raise OperationsError("پذیرش مشتری فقط پس از آماده‌شدن پیشنهاد قابل ثبت است.")
        evidence_ref = self._required(evidence_ref, "مدرک پذیرش مشتری")
        self.db.execute(
            "UPDATE orders SET status='customer_accepted',acceptance_evidence=?,updated_at=? WHERE id=?",
            (evidence_ref, utc_now(), order_id),
        )
        lead_id = self.db.execute(
            "SELECT lead_id FROM orders WHERE id=?", (order_id,)
        ).fetchone()["lead_id"]
        self.db.execute(
            "UPDATE leads SET status='converted',updated_at=? WHERE id=?",
            (utc_now(), lead_id),
        )
        self._event("order.customer_accepted", order_id, evidence_ref)

    def create_project(self, *, order_id: str, title: str, scope: str) -> str:
        row = self.db.execute(
            "SELECT status FROM orders WHERE id=?", (order_id,)
        ).fetchone()
        if not row or row["status"] != "customer_accepted":
            raise OperationsError("پروژه فقط پس از ثبت شواهد پذیرش مشتری ایجاد می‌شود.")
        project_id = str(uuid.uuid4())
        now = utc_now()
        self.db.execute(
            "INSERT INTO projects(id,order_id,title,scope,created_at,updated_at) VALUES(?,?,?,?,?,?)",
            (project_id, order_id, self._required(title, "عنوان پروژه"),
             self._required(scope, "دامنه پروژه"), now, now),
        )
        self._event("project.created", project_id, order_id)
        return project_id

    def add_project_task(self, *, project_id: str, title: str, details: str = "") -> str:
        if not self.db.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
            raise OperationsError("پروژه موردنظر وجود ندارد.")
        task_id = str(uuid.uuid4())
        now = utc_now()
        self.db.execute(
            "INSERT INTO project_tasks(id,project_id,title,details,created_at,updated_at) VALUES(?,?,?,?,?,?)",
            (task_id, project_id, self._required(title, "عنوان وظیفه"),
             details.strip(), now, now),
        )
        self._event("project_task.created", task_id, project_id)
        return task_id

    def update_project_task(self, task_id: str, *, status: str,
                            output_ref: str = "") -> None:
        if status not in {"queued", "running", "done", "blocked"}:
            raise OperationsError("وضعیت وظیفه پروژه نامعتبر است.")
        row = self.db.execute(
            "SELECT project_id FROM project_tasks WHERE id=?", (task_id,)
        ).fetchone()
        if not row:
            raise OperationsError("وظیفه پروژه وجود ندارد.")
        if status == "done" and not output_ref.strip():
            raise OperationsError("تکمیل وظیفه نیازمند مرجع خروجی است.")
        project_id = row["project_id"]
        self.db.execute(
            "UPDATE project_tasks SET status=?,output_ref=?,updated_at=? WHERE id=?",
            (status, output_ref.strip(), utc_now(), task_id),
        )
        states = [r["status"] for r in self.db.execute(
            "SELECT status FROM project_tasks WHERE project_id=?", (project_id,)
        ).fetchall()]
        if any(state == "blocked" for state in states):
            project_status = "blocked"
        elif states and all(state == "done" for state in states):
            project_status = "qa_pending"
        elif any(state in {"running", "done"} for state in states):
            project_status = "in_progress"
        else:
            project_status = "planned"
        self.db.execute(
            "UPDATE projects SET status=?,updated_at=? WHERE id=?",
            (project_status, utc_now(), project_id),
        )
        self._event("project_task.updated", task_id, status)

    def record_qa(self, *, project_id: str, version: str,
                  criteria: list[dict[str, Any]], result: str, notes: str = "") -> str:
        if not self.db.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone():
            raise OperationsError("پروژه موردنظر وجود ندارد.")
        tasks = self.db.execute(
            "SELECT status FROM project_tasks WHERE project_id=?", (project_id,)
        ).fetchall()
        if not tasks or any(task["status"] != "done" for task in tasks):
            raise OperationsError("QA فقط پس از تکمیل همه وظایف و ثبت مرجع خروجی مجاز است.")
        if result not in {"pass", "fail"}:
            raise OperationsError("نتیجه QA باید pass یا fail باشد.")
        if not criteria or any(
            not item.get("criterion") or item.get("result") not in {"pass", "fail", "blocked"}
            for item in criteria
        ):
            raise OperationsError("هر معیار QA باید عنوان و نتیجه pass/fail/blocked داشته باشد.")
        if result == "pass" and any(item["result"] != "pass" for item in criteria):
            raise OperationsError("گزارش QA نمی‌تواند با وجود معیار ناموفق، pass ثبت شود.")
        if result == "fail" and all(item["result"] == "pass" for item in criteria):
            raise OperationsError("برای ثبت fail باید دست‌کم یک معیار ناموفق یا مسدود باشد.")
        report_id = str(uuid.uuid4())
        self.db.execute(
            "INSERT INTO qa_reports(id,project_id,version,criteria_json,result,notes,created_at) VALUES(?,?,?,?,?,?,?)",
            (report_id, project_id, self._required(version, "نسخه خروجی"),
             json.dumps(criteria, ensure_ascii=False, sort_keys=True),
             result, notes.strip(), utc_now()),
        )
        self.db.execute(
            "UPDATE projects SET status=?,updated_at=? WHERE id=?",
            ("qa_passed" if result == "pass" else "in_progress", utc_now(), project_id),
        )
        self._event("project.qa_recorded", report_id, f"{project_id}:{result}")
        return report_id

    def create_content_draft(
        self, *, title: str, body: str, channel: str = "eitaa",
        sources: list[str] | None = None, visual_brief: str = "",
        claim_reviewed: bool = False,
    ) -> str:
        content_id = str(uuid.uuid4())
        now = utc_now()
        if not isinstance(channel, str) or not channel.strip():
            raise OperationsError("نام کانال نباید خالی باشد.")
        if type(claim_reviewed) is not bool:
            raise OperationsError("وضعیت بازبینی ادعاهای محتوا معتبر نیست.")
        normalized_title = self._required(title, "عنوان محتوا")
        normalized_body = self._required(body, "متن محتوا")
        normalized_sources = self._normalize_content_sources(sources)
        normalized_visual_brief = self._normalize_visual_brief(visual_brief)
        claim_review_sha256 = (
            self._content_claim_review_digest(
                normalized_title, normalized_body, normalized_sources, normalized_visual_brief
            )
            if claim_reviewed else ""
        )
        self.db.execute(
            """INSERT INTO content_drafts
               (id,title,body,channel,sources_json,visual_brief,claim_review_required,
                claim_review_sha256,qa_status,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (content_id, normalized_title, normalized_body, channel.strip(),
             json.dumps(normalized_sources, ensure_ascii=False), normalized_visual_brief,
             int(claim_reviewed), claim_review_sha256,
             "needs_review" if claim_reviewed else "draft", now, now),
        )
        self._event(
            "content_draft.created", content_id,
            f"{channel.strip()}; claim_review_required={claim_reviewed}",
        )
        return content_id

    def _invalidate_content_qa_for_media_change(self, content_id: str, detail: str) -> None:
        now = utc_now()
        cursor = self.db.execute(
            """UPDATE content_drafts
               SET qa_status=CASE
                   WHEN qa_status='blocked' THEN 'blocked'
                   WHEN claim_review_required=1 THEN 'needs_review'
                   ELSE 'draft'
               END,
                   updated_at=?
               WHERE id=? AND qa_status<>'draft'""",
            (now, content_id),
        )
        if cursor.rowcount:
            self._event("content_draft.qa_invalidated_by_media_change", content_id, detail)

    def add_content_asset(self, content_id: str, source_path: str | Path) -> str:
        draft = self.get_content_draft(content_id)
        if draft is None:
            raise OperationsError("پیش‌نویس محتوا برای افزودن رسانه پیدا نشد.")
        try:
            source = Path(source_path).expanduser().resolve(strict=True)
            if not source.is_file():
                raise OperationsError("رسانه انتخاب‌شده فایل معتبر نیست.")
            size = source.stat().st_size
            if size <= 0 or size > 20 * 1024 * 1024:
                raise OperationsError("حجم هر رسانه باید بین ۱ بایت تا ۲۰ مگابایت باشد.")
            payload = source.read_bytes()
            if len(payload) != size or not payload:
                raise OperationsError("اندازه رسانه هنگام خواندن تغییر کرده یا فایل خالی است.")
            try:
                mime = validate_media_payload(source.name, payload)
            except MediaValidationError as exc:
                raise OperationsError(
                    f"{exc} تصویر باید واقعاً قابل رمزگشایی باشد؛ MP4 و PDF فقط بررسی ساختاری محدود دارند و رمزگشایی کامل یا پویش بدافزار انجام نمی‌شود."
                ) from exc
            folder = app_data_dir() / "content-assets" / content_id
            folder.mkdir(parents=True, exist_ok=True)
            asset_id = uuid.uuid4().hex
            suffix = source.suffix.lower()[:12]
            target = folder / f"{asset_id}{suffix}"
            target.write_bytes(payload)
            digest = hashlib.sha256(payload).hexdigest()
            now = utc_now()
            self.db.execute(
                """INSERT INTO content_assets
                   (id,content_id,name,stored_path,mime_type,size_bytes,sha256,created_at)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (asset_id, content_id, source.name, str(target), mime, size, digest, now),
            )
            self._event("content_asset.added", content_id, f"{asset_id}:{digest}")
            self._invalidate_content_qa_for_media_change(content_id, f"added:{asset_id}:{digest}")
            cancelled = self.db.execute(
                """UPDATE content_calendar SET status='cancelled',updated_at=?
                   WHERE content_id=? AND status='planned'
                     AND publication_state IN ('internal','ready')""",
                (now, content_id),
            ).rowcount
            if cancelled:
                self._event("content_calendar.invalidated_by_media_change", content_id,
                            f"cancelled_schedules={cancelled}")
            return asset_id
        except OSError as exc:
            raise OperationsError(f"کپی رسانه ناموفق بود: {exc}") from exc

    def list_content_assets(self, content_id: str) -> list[dict[str, Any]]:
        rows = self.db.execute(
            "SELECT * FROM content_assets WHERE content_id=? ORDER BY created_at,id",
            (content_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def delete_content_asset(self, asset_id: str) -> None:
        row = self.db.execute(
            "SELECT * FROM content_assets WHERE id=?", (asset_id,)
        ).fetchone()
        if row is None:
            raise OperationsError("رسانه انتخاب‌شده پیدا نشد.")
        try:
            Path(row["stored_path"]).unlink(missing_ok=True)
        except OSError as exc:
            raise OperationsError("پاک‌کردن فایل رسانه ناموفق بود؛ رکورد برای بازیابی حفظ شد.") from exc
        self.db.execute("DELETE FROM content_assets WHERE id=?", (asset_id,))
        self._event("content_asset.deleted", row["content_id"], asset_id)
        self._invalidate_content_qa_for_media_change(
            row["content_id"], f"deleted:{asset_id}:{row['sha256']}"
        )
        cancelled = self.db.execute(
            """UPDATE content_calendar SET status='cancelled',updated_at=?
               WHERE content_id=? AND status='planned'
                 AND publication_state IN ('internal','ready')""",
            (utc_now(), row["content_id"]),
        ).rowcount
        if cancelled:
            self._event("content_calendar.invalidated_by_media_change", row["content_id"],
                        f"cancelled_schedules={cancelled}")

    def verify_content_asset(self, asset: dict[str, Any]) -> bool:
        try:
            path = Path(asset["stored_path"])
            payload = path.read_bytes()
            return (
                len(payload) == int(asset["size_bytes"])
                and hashlib.sha256(payload).hexdigest() == asset["sha256"]
                and validate_media_payload(
                    asset["name"], payload, expected_mime=asset["mime_type"]
                ) == asset["mime_type"]
            )
        except (KeyError, OSError, TypeError, ValueError):
            return False

    @staticmethod
    def _normalize_content_sources(sources: list[str] | None) -> list[str]:
        if sources is None:
            return []
        if not isinstance(sources, list) or any(
            not isinstance(item, str) or not item.strip() for item in sources
        ):
            raise OperationsError("فهرست منابع محتوا معتبر نیست.")
        return list(dict.fromkeys(item.strip() for item in sources))

    @staticmethod
    def _normalize_visual_brief(value: str) -> str:
        if not isinstance(value, str):
            raise OperationsError("بریف بصری باید متن باشد.")
        normalized = value.strip()
        if len(normalized) > 2500 or "\x00" in normalized:
            raise OperationsError("بریف بصری نامعتبر یا بیش از ۲۵۰۰ نویسه است.")
        return normalized

    def list_content_drafts(self) -> list[dict[str, Any]]:
        rows = self.db.execute(
            "SELECT * FROM content_drafts ORDER BY updated_at DESC, created_at DESC"
        )
        result = []
        for row in rows:
            item = dict(row)
            item["sources"] = json.loads(item.pop("sources_json"))
            result.append(item)
        return result

    def get_content_draft(self, content_id: str) -> dict[str, Any] | None:
        row = self.db.execute(
            "SELECT * FROM content_drafts WHERE id=?", (content_id,)
        ).fetchone()
        if row is None:
            return None
        item = dict(row)
        item["sources"] = json.loads(item.pop("sources_json"))
        return item

    @staticmethod
    def content_is_ready_for_owner_approval(draft: dict[str, Any] | None) -> bool:
        """Allow a final owner decision after AI preflight, without a separate manual QA gate."""
        if not isinstance(draft, dict):
            return False
        if draft.get("qa_status") == "passed":
            return True
        return (
            draft.get("qa_status") == "needs_review"
            and draft.get("claim_review_required") == 1
        )

    @staticmethod
    def content_publication_review_digest(
        draft: dict[str, Any], assets: list[dict[str, Any]]
    ) -> str:
        """Fingerprint exactly the owner-visible draft and attachment metadata at review time."""
        if not isinstance(draft, dict) or not isinstance(assets, list):
            raise OperationsError("نسخه بازبینی‌شده برای تأیید انتشار معتبر نیست.")
        asset_snapshot = []
        for asset in assets:
            if not isinstance(asset, dict):
                raise OperationsError("اطلاعات رسانه در نسخه بازبینی‌شده معتبر نیست.")
            asset_snapshot.append({
                key: asset.get(key)
                for key in ("id", "name", "mime_type", "size_bytes", "sha256")
            })
        asset_snapshot.sort(key=lambda item: str(item.get("id") or ""))
        payload = {
            "draft": {
                key: draft.get(key)
                for key in (
                    "id", "title", "body", "channel", "sources", "visual_brief",
                    "qa_status", "claim_review_required", "claim_review_sha256",
                )
            },
            "assets": asset_snapshot,
        }
        encoded = json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def validate_content_disclosure(self, content_id: str) -> None:
        draft = self.get_content_draft(content_id)
        if draft is None:
            raise OperationsError("پیش‌نویس محتوا وجود ندارد.")
        validate_hypothetical_sample_disclosure(
            draft["body"], draft.get("visual_brief", "")
        )

    @staticmethod
    def _content_claim_review_digest(
        title: str, body: str, sources: list[str], visual_brief: str
    ) -> str:
        payload = json.dumps(
            {
                "title": title,
                "body": body,
                "sources": sources,
                "visual_brief": visual_brief,
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def validate_content_claim_review(self, content_id: str) -> None:
        """Reject publication when a mission-reviewed draft changed after claim review."""
        draft = self.get_content_draft(content_id)
        if draft is None:
            raise OperationsError("پیش‌نویس محتوا وجود ندارد.")
        if not draft.get("claim_review_required"):
            return
        expected = draft.get("claim_review_sha256", "")
        actual = self._content_claim_review_digest(
            draft["title"], draft["body"], draft["sources"], draft.get("visual_brief", "")
        )
        if (
            not isinstance(expected, str)
            or len(expected) != 64
            or not hmac.compare_digest(expected, actual)
        ):
            raise OperationsError(
                "متن، عنوان، منابع یا بریف رسانه پس از بازبینی ادعاها تغییر کرده است؛ "
                "برای انتشار، نسخه تازه را از مسیر تولید و بازبینی محتوا وارد کن."
            )

    def update_content_draft(
        self, content_id: str, *, title: str, body: str,
        sources: list[str] | None = None, visual_brief: str | None = None,
    ) -> int:
        current = self.get_content_draft(content_id)
        if current is None:
            raise OperationsError("پیش‌نویس محتوا وجود ندارد.")
        normalized_title = self._required(title, "عنوان محتوا")
        normalized_body = self._required(body, "متن محتوا")
        normalized_sources = self._normalize_content_sources(
            current["sources"] if sources is None else sources
        )
        normalized_visual_brief = self._normalize_visual_brief(
            current.get("visual_brief", "") if visual_brief is None else visual_brief
        )
        revision_no = self.db.execute(
            "SELECT COALESCE(MAX(revision_no),0)+1 FROM content_draft_revisions WHERE content_id=?",
            (content_id,),
        ).fetchone()[0]
        now = utc_now()
        self.db.execute(
            """INSERT INTO content_draft_revisions
               (id,content_id,revision_no,title,body,body_sha256,visual_brief,sources_json,created_at)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (str(uuid.uuid4()), content_id, revision_no, current["title"],
             current["body"], hashlib.sha256(current["body"].encode("utf-8")).hexdigest(),
             current.get("visual_brief", ""), json.dumps(current["sources"], ensure_ascii=False), now),
        )
        publication_fields_changed = (
            current["title"] != normalized_title
            or current["body"] != normalized_body
            or current["sources"] != normalized_sources
            or current.get("visual_brief", "") != normalized_visual_brief
        )
        self.db.execute(
            """UPDATE content_drafts
               SET title=?,body=?,sources_json=?,visual_brief=?,
                   qa_status=CASE WHEN ? THEN 'draft' ELSE qa_status END,updated_at=?
               WHERE id=?""",
            (normalized_title, normalized_body,
             json.dumps(normalized_sources, ensure_ascii=False),
             normalized_visual_brief, int(publication_fields_changed), now, content_id),
        )
        cancelled = 0
        if publication_fields_changed:
            cancelled = self.db.execute(
                """UPDATE content_calendar SET status='cancelled',updated_at=?
                   WHERE content_id=? AND status='planned'
                     AND publication_state IN ('internal','ready')""",
                (now, content_id),
            ).rowcount
        self._event(
            "content_draft.revised", content_id,
            f"revision={revision_no}; publication_fields_changed={publication_fields_changed}",
        )
        if cancelled:
            self._event(
                "content_calendar.invalidated_by_revision", content_id,
                f"cancelled_schedules={cancelled}",
            )
        return revision_no

    def list_content_revisions(self, content_id: str) -> list[dict[str, Any]]:
        rows = self.db.execute(
            "SELECT * FROM content_draft_revisions WHERE content_id=? ORDER BY revision_no DESC",
            (content_id,),
        )
        result = []
        for row in rows:
            item = dict(row)
            item["sources"] = json.loads(item.pop("sources_json"))
            result.append(item)
        return result

    def plan_content_publication(
        self, content_id: str, scheduled_at: str, *, owner_confirmed: bool = False,
        destination: str = "", expected_review_digest: str | None = None,
    ) -> str:
        """Create a schedule under a write lock, binding it to the reviewed owner snapshot."""
        try:
            if self.db.in_transaction:
                self.db.commit()
            self.db.execute("BEGIN IMMEDIATE")
            return self._plan_content_publication_locked(
                content_id, scheduled_at, owner_confirmed=owner_confirmed,
                destination=destination, expected_review_digest=expected_review_digest,
            )
        except sqlite3.Error as exc:
            if self.db.in_transaction:
                self.db.rollback()
            raise OperationsError(
                "ثبت زمان‌بندی به‌دلیل قفل یا خطای پایگاه داده انجام نشد؛ هیچ انتشار جدیدی مجاز نشد."
            ) from exc
        except Exception:
            if self.db.in_transaction:
                self.db.rollback()
            raise

    def _plan_content_publication_locked(
        self, content_id: str, scheduled_at: str, *, owner_confirmed: bool = False,
        destination: str = "", expected_review_digest: str | None = None,
    ) -> str:
        draft = self.get_content_draft(content_id)
        if draft is None:
            raise OperationsError("پیش‌نویس محتوا وجود ندارد.")
        self.validate_content_disclosure(content_id)
        self.validate_content_claim_review(content_id)
        if not self.content_is_ready_for_owner_approval(draft):
            raise OperationsError(
                "برای برنامه‌ریزی، پیش‌نویس باید QA کامل داشته باشد یا از بازبینی خودکار ادعاها عبور کرده باشد."
            )
        if owner_confirmed is not True:
            raise OperationsError("ثبت زمان انتشار نیازمند تأیید صریح مالک است.")
        if not isinstance(scheduled_at, str):
            raise OperationsError("زمان انتشار معتبر نیست.")
        try:
            parsed = datetime.fromisoformat(scheduled_at)
        except ValueError as exc:
            raise OperationsError("زمان انتشار باید تاریخ و ساعت معتبر ISO باشد.") from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise OperationsError("زمان انتشار باید منطقه زمانی مشخص داشته باشد.")
        if parsed <= datetime.now().astimezone():
            raise OperationsError("زمان انتشار باید در آینده باشد.")

        normalized_destination = ""
        publication_state = "internal"
        attachments = self.list_content_assets(content_id)
        if expected_review_digest is not None:
            actual_review_digest = self.content_publication_review_digest(draft, attachments)
            if (
                not isinstance(expected_review_digest, str)
                or len(expected_review_digest) != 64
                or not hmac.compare_digest(expected_review_digest, actual_review_digest)
            ):
                raise OperationsError(
                    "نسخه پیش‌نویس یا رسانه‌ها با آنچه مالک بازبینی کرده یکسان نیست؛ "
                    "زمان‌بندی ثبت نشد و باید نسخه تازه دوباره بازبینی شود."
                )
        if destination:
            if draft.get("channel") != "eitaa":
                raise OperationsError(
                    "این پیش‌نویس برای کانال ایتا ثبت نشده است؛ انتشار آن به مقصد ایتا مجاز نیست."
                )
            from .eitaayar import EitaaYarClient, EitaaYarError
            try:
                normalized_destination = EitaaYarClient.validate_chat_id(destination)
            except EitaaYarError as exc:
                raise OperationsError(str(exc)) from exc
            if len(attachments) > 1:
                raise OperationsError("زمان‌بندی انتشار فعلاً فقط یک رسانه برای هر پست پشتیبانی می‌کند.")
            if not attachments and len(draft["body"]) > 4000:
                raise OperationsError("متن انتشار نمی‌تواند بیش از ۴۰۰۰ نویسه باشد.")
            if attachments and len(draft["body"]) > 1000:
                raise OperationsError("زیرنویس رسانه برای انتشار زمان‌بندی‌شده باید حداکثر ۱۰۰۰ نویسه باشد.")
            if not all(self.verify_content_asset(asset) for asset in attachments):
                raise OperationsError("هش یکی از رسانه‌ها تغییر کرده است؛ زمان‌بندی مسدود شد.")
            publication_state = "ready"

        attachment_snapshot = [
            {
                "id": asset["id"], "name": asset["name"],
                "stored_path": asset["stored_path"], "mime_type": asset["mime_type"],
                "size_bytes": asset["size_bytes"], "sha256": asset["sha256"],
            }
            for asset in attachments
        ]
        now = utc_now()
        item_id = str(uuid.uuid4())
        normalized_time = parsed.isoformat(timespec="minutes")
        body_digest = hashlib.sha256(draft["body"].encode("utf-8")).hexdigest()
        self.db.execute(
            """INSERT INTO content_calendar
               (id,content_id,scheduled_at,status,owner_approved,created_at,updated_at,
                publication_state,destination,approved_body_sha256,attachments_json)
               VALUES(?,?,?,'planned',1,?,?,?,?,?,?)""",
            (
                item_id, content_id, normalized_time, now, now, publication_state,
                normalized_destination, body_digest,
                json.dumps(attachment_snapshot, ensure_ascii=False, sort_keys=True),
            ),
        )
        self._event(
            "content_calendar.planned", item_id,
            f"{content_id}:{normalized_time}; destination={normalized_destination}; state={publication_state}",
        )
        self.db.commit()
        return item_id

    def get_content_calendar_item(self, schedule_id: str) -> dict[str, Any] | None:
        row = self.db.execute(
            """SELECT c.*, d.title, d.body, d.channel, d.qa_status, d.claim_review_required
               FROM content_calendar c JOIN content_drafts d ON d.id=c.content_id
               WHERE c.id=?""",
            (schedule_id,),
        ).fetchone()
        if row is None:
            return None
        item = dict(row)
        item["attachments"] = json.loads(item.pop("attachments_json"))
        return item

    def list_content_calendar(self, *, include_cancelled: bool = False) -> list[dict[str, Any]]:
        where = "" if include_cancelled else "WHERE c.status<>'cancelled'"
        rows = self.db.execute(
            f"""SELECT c.*, d.title, d.body, d.channel, d.qa_status, d.claim_review_required
                FROM content_calendar c JOIN content_drafts d ON d.id=c.content_id
                {where} ORDER BY c.scheduled_at ASC"""
        )
        result = []
        for row in rows:
            item = dict(row)
            item["attachments"] = json.loads(item.pop("attachments_json"))
            result.append(item)
        return result

    def list_due_content_calendar(
        self, *, now: datetime | None = None, max_late_minutes: int = 15
    ) -> list[dict[str, Any]]:
        current = now or datetime.now().astimezone()
        if current.tzinfo is None or current.utcoffset() is None:
            raise OperationsError("زمان بررسی زمان‌بندی باید منطقه زمانی داشته باشد.")
        due = []
        for item in self.list_content_calendar():
            if (
                item["status"] != "planned"
                or item["publication_state"] != "ready"
                or item.get("owner_approved") != 1
            ):
                continue
            try:
                scheduled = datetime.fromisoformat(item["scheduled_at"])
            except ValueError:
                continue
            if scheduled.tzinfo is None or scheduled.utcoffset() is None:
                continue
            delay = (current - scheduled.astimezone(current.tzinfo)).total_seconds()
            if 0 <= delay <= max_late_minutes * 60:
                due.append(item)
        return due

    def expire_overdue_content_schedules(
        self, *, now: datetime | None = None, max_late_minutes: int = 15
    ) -> int:
        current = now or datetime.now().astimezone()
        expired = 0
        for item in self.list_content_calendar():
            if item["status"] != "planned" or item["publication_state"] != "ready":
                continue
            try:
                scheduled = datetime.fromisoformat(item["scheduled_at"])
            except ValueError:
                continue
            if scheduled.tzinfo is None or scheduled.utcoffset() is None:
                continue
            delay = (current - scheduled.astimezone(current.tzinfo)).total_seconds()
            if delay > max_late_minutes * 60:
                self.db.execute(
                    """UPDATE content_calendar SET publication_state='expired',
                       publication_error=?,updated_at=?
                       WHERE id=? AND status='planned' AND publication_state='ready'""",
                    ("موعد انتشار بیش از ۱۵ دقیقه گذشته بود؛ برای جلوگیری از انتشار دیرهنگام متوقف شد.", utc_now(), item["id"]),
                )
                self._event("content_calendar.expired", item["id"], "late_schedule")
                expired += 1
        if expired:
            self.db.commit()
        return expired

    def begin_scheduled_publication(self, schedule_id: str) -> bool:
        now = utc_now()
        cursor = self.db.execute(
            """UPDATE content_calendar SET publication_state='sending',
               attempted_at=?,publication_error='',updated_at=?
               WHERE id=? AND status='planned' AND publication_state='ready'
                 AND owner_approved=1""",
            (now, now, schedule_id),
        )
        if cursor.rowcount != 1:
            return False
        self._event("content_calendar.send_started", schedule_id)
        self.db.commit()
        return True

    def complete_scheduled_publication(
        self, schedule_id: str, *, message_id: str | int | None,
        chat_id: str | int | None, chat_username: str = "",
    ) -> None:
        cursor = self.db.execute(
            """UPDATE content_calendar SET status='published',publication_state='published',
               published_message_id=?,published_chat_id=?,published_chat_username=?,
               publication_error='',updated_at=?
               WHERE id=? AND status='planned' AND publication_state='sending'""",
            (str(message_id or ""), str(chat_id or ""), chat_username, utc_now(), schedule_id),
        )
        if cursor.rowcount != 1:
            raise OperationsError("وضعیت زمان‌بندی برای ثبت نتیجه انتشار تغییر کرده است.")
        self._event("content_calendar.published", schedule_id, f"message_id={message_id}")
        self.db.commit()

    def fail_scheduled_publication(
        self, schedule_id: str, error: str, *, ambiguous: bool = True
    ) -> None:
        state = "ambiguous" if ambiguous else "failed"
        cursor = self.db.execute(
            """UPDATE content_calendar SET publication_state=?,publication_error=?,updated_at=?
               WHERE id=? AND status='planned' AND publication_state='sending'""",
            (state, str(error)[:2000], utc_now(), schedule_id),
        )
        if cursor.rowcount:
            self._event(f"content_calendar.{state}", schedule_id, str(error)[:500])
            self.db.commit()

    def reconcile_interrupted_publications(self) -> int:
        rows = self.db.execute(
            "SELECT id FROM content_calendar WHERE status='planned' AND publication_state='sending'"
        ).fetchall()
        for row in rows:
            self.db.execute(
                """UPDATE content_calendar SET publication_state='ambiguous',
                   publication_error=?,updated_at=? WHERE id=?""",
                ("برنامه هنگام ارسال قبلی بسته شده است؛ برای جلوگیری از ارسال تکراری نیازمند بررسی دستی است.",
                 utc_now(), row["id"]),
            )
            self._event("content_calendar.ambiguous", row["id"], "interrupted_process")
        if rows:
            self.db.commit()
        return len(rows)

    def cancel_content_schedule(self, schedule_id: str) -> None:
        cursor = self.db.execute(
            """UPDATE content_calendar SET status='cancelled',updated_at=?
               WHERE id=? AND status='planned'
                 AND publication_state NOT IN ('sending','published')""",
            (utc_now(), schedule_id),
        )
        if cursor.rowcount != 1:
            raise OperationsError("برنامه پیدا نشد، در حال ارسال است یا قبلاً تغییر وضعیت داده است.")
        self._event("content_calendar.cancelled", schedule_id)
        self.db.commit()

    CONTENT_QA_CHECKS = (
        "sources_and_claims_verified",
        "facts_and_numbers_checked",
        "media_and_font_rights_cleared",
        "media_matches_approved_brief",
        "privacy_and_consent_checked",
        "brand_voice_checked",
        "proofread_and_formatted",
        "platform_policy_checked",
    )

    def set_content_qa(self, content_id: str, status: str) -> None:
        if status != "needs_review":
            raise OperationsError("وضعیت «گذرانده» یا «مسدود» فقط از طریق ثبت چک‌لیست کامل QA مجاز است.")
        row = self.db.execute(
            "SELECT id,qa_status FROM content_drafts WHERE id=?", (content_id,)
        ).fetchone()
        if not row:
            raise OperationsError("پیش‌نویس محتوا وجود ندارد.")
        if row["qa_status"] == "blocked":
            raise OperationsError(
                "وضعیت QA مسدود فقط با ثبت دوباره چک‌لیست کامل و موفق قابل رفع است."
            )
        now = utc_now()
        self.db.execute(
            "UPDATE content_drafts SET qa_status=?,updated_at=? WHERE id=?",
            (status, now, content_id),
        )
        cancelled = self.db.execute(
            """UPDATE content_calendar SET status='cancelled',updated_at=?
               WHERE content_id=? AND status='planned'
                 AND publication_state IN ('internal','ready')""",
            (now, content_id),
        ).rowcount
        self._event("content_draft.qa_updated", content_id, status)
        if cancelled:
            self._event(
                "content_calendar.invalidated_by_qa_change", content_id,
                f"cancelled_schedules={cancelled}",
            )

    def record_content_qa(
        self, content_id: str, checks: dict[str, bool], *, notes: str = ""
    ) -> str:
        if not isinstance(checks, dict) or set(checks) != set(self.CONTENT_QA_CHECKS):
            raise OperationsError("چک‌لیست QA محتوا باید همه معیارهای الزامی را داشته باشد.")
        if not isinstance(notes, str):
            raise OperationsError("یادداشت QA باید متن باشد.")
        if any(type(checks[key]) is not bool for key in self.CONTENT_QA_CHECKS):
            raise OperationsError("نتیجه هر معیار QA باید درست/نادرست باشد.")
        row = self.db.execute(
            "SELECT id FROM content_drafts WHERE id=?", (content_id,)
        ).fetchone()
        if not row:
            raise OperationsError("پیش‌نویس محتوا وجود ندارد.")
        self.validate_content_disclosure(content_id)
        result = "passed" if all(checks.values()) else "blocked"
        review_id = str(uuid.uuid4())
        now = utc_now()
        self.db.execute(
            """INSERT INTO content_qa_reviews
               (id,content_id,checks_json,result,notes,created_at)
               VALUES(?,?,?,?,?,?)""",
            (review_id, content_id,
             json.dumps(checks, ensure_ascii=False, sort_keys=True),
             result, notes.strip(), now),
        )
        self.db.execute(
            "UPDATE content_drafts SET qa_status=?,updated_at=? WHERE id=?",
            (result, now, content_id),
        )
        cancelled = 0
        if result != "passed":
            cancelled = self.db.execute(
                """UPDATE content_calendar SET status='cancelled',updated_at=?
                   WHERE content_id=? AND status='planned'
                     AND publication_state IN ('internal','ready')""",
                (now, content_id),
            ).rowcount
        self._event(
            "content_draft.qa_reviewed", content_id,
            json.dumps({"review_id": review_id, "result": result,
                        "checks": checks}, ensure_ascii=False, sort_keys=True),
        )
        if cancelled:
            self._event(
                "content_calendar.invalidated_by_qa_change", content_id,
                f"cancelled_schedules={cancelled}",
            )
        return review_id

    def list_content_qa_reviews(self, content_id: str) -> list[dict[str, Any]]:
        rows = self.db.execute(
            "SELECT * FROM content_qa_reviews WHERE content_id=? ORDER BY created_at DESC",
            (content_id,),
        )
        result = []
        for row in rows:
            item = dict(row)
            item["checks"] = json.loads(item.pop("checks_json"))
            result.append(item)
        return result

    def record_kpi(self, *, period_start: str, period_end: str,
                   audience: int = 0, leads: int = 0, qualified_leads: int = 0,
                   orders: int = 0, revenue_minor: int = 0, cost_minor: int = 0,
                   deliveries: int = 0, accepted_deliveries: int = 0,
                   notes: str = "") -> str:
        values = [audience, leads, qualified_leads, orders, revenue_minor,
                  cost_minor, deliveries, accepted_deliveries]
        if any(v < 0 for v in values):
            raise OperationsError("مقادیر KPI نمی‌توانند منفی باشند.")
        if period_end < period_start or qualified_leads > leads or accepted_deliveries > deliveries:
            raise OperationsError("بازه یا نسبت‌های KPI ناسازگار است.")
        snapshot_id = str(uuid.uuid4())
        self.db.execute(
            """INSERT INTO kpi_snapshots
            (id,period_start,period_end,audience,leads,qualified_leads,orders,revenue_minor,cost_minor,deliveries,accepted_deliveries,notes,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (snapshot_id, period_start, period_end, *values, notes.strip(), utc_now()),
        )
        self._event("kpi_snapshot.created", snapshot_id, f"{period_start}:{period_end}")
        return snapshot_id

    def counts(self) -> dict[str, int]:
        tables = ("market_evidence", "customer_segments", "service_offers",
                  "capability_tests", "leads", "orders", "proposals",
                  "projects", "project_tasks", "content_drafts", "content_qa_reviews",
                  "content_draft_revisions", "content_calendar", "qa_reports", "kpi_snapshots")
        return {table: self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in tables}

    def list_records(self, table: str) -> list[dict[str, Any]]:
        allowed = {"market_evidence", "customer_segments", "service_offers",
                   "capability_tests", "leads", "orders", "proposals",
                   "projects", "project_tasks", "content_drafts", "content_qa_reviews",
                   "content_draft_revisions", "content_calendar", "qa_reports", "kpi_snapshots"}
        if table not in allowed:
            raise OperationsError("نام جدول مجاز نیست.")
        return [dict(row) for row in self.db.execute(f"SELECT * FROM {table} ORDER BY created_at DESC")]
