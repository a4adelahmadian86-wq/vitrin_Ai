from __future__ import annotations

import sys
import os
import io
import warnings
import hashlib
import hmac
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from pathlib import Path
from datetime import datetime

from PIL import Image, ImageOps, ImageTk

from .browser import (FirefoxProfile, EITAA_WEB, PROFILE_NAME, app_data_dir, AI_WEB_PROVIDERS, DEFAULT_AI_PROVIDER, probe_ai_provider)
from .store import Store, DatabaseIntegrityError
from .backup import BackupScheduler
from . import __version__
from .workflow import WorkflowEngine, WorkflowError
from .operations import BusinessOperations, OperationsError
from .web_handoff import WebAIHandoff, WebAIHandoffError
from .chatgpt_web import (
    ChatGPTWebAutomation, ChatGPTLoginRequired, ChatGPTPageUnsupported,
    ChatGPTResponseTimeout, ChatGPTSubmissionNotAttempted, ChatGPTWebError,
)
from .ai_provider import AIConsent, AIProviderError, GroqAIProvider, WindowsDPAPISecretStore, PRIMARY_MODEL, FAST_MODEL, EVALUATION_ONLY_MODELS
from .missions import MissionManager, MissionError, MISSION_SCOPES, SUPPORTED_MISSION_SCOPES
from .mission_executor import GroqMissionExecutor, MissionExecutionError
from .research import ResearchError, build_channel_research_queries, collect_market_research_pinned, persist_research_results
from .eitaa import (MarionetteClient, inspect_eitaa_channel_page, EitaaConnectionError, EitaaPageError)
from .eitaa_public import (PublicEitaaChannelReader, PublicChannelError, build_public_post_inspiration_brief)
from .channel_analytics import (
    analyze_channel_topics,
    build_channel_performance_brief,
    extract_selected_topic_draft,
    summarize_public_channel,
)
from .eitaayar import EitaaYarClient, EitaaYarTokenStore, EitaaYarError, EitaaYarPreflightError
from .media import detect_media_mime
from .local_time import local_wall_time_to_aware
from .quality import (
    normalize_source_url,
    parse_claim_ledger,
    research_page_snapshot_sha256,
    extract_tagged_block,
    validate_claim_evidence,
    validate_semantic_review,
    validate_final_draft_review,
)


CONTENT_QA_LABELS = {
    "sources_and_claims_verified": "منابع و ادعاها بررسی شده‌اند",
    "facts_and_numbers_checked": "واقعیت‌ها و اعداد بررسی شده‌اند",
    "media_and_font_rights_cleared": "حقوق رسانه و قلم بررسی شده است",
    "media_matches_approved_brief": "رسانه با بریف تأییدشده مطابقت دارد",
    "privacy_and_consent_checked": "حریم خصوصی و رضایت رعایت شده است",
    "brand_voice_checked": "لحن برند رعایت شده است",
    "proofread_and_formatted": "متن و قالب‌بندی بازبینی شده است",
    "platform_policy_checked": "سیاست‌های پلتفرم بررسی شده‌اند",
}

CONTENT_QA_QUESTIONS = (
    ("sources_and_claims_verified", "منابع و ادعاهای factual بررسی و راستی‌آزمایی شده‌اند؟"),
    ("facts_and_numbers_checked", "اعداد، تاریخ‌ها و اطلاعات با منبع اولیه تطبیق داده شده‌اند؟"),
    ("media_and_font_rights_cleared", "حق استفاده از تصویر، ویدئو، موسیقی و فونت روشن است؟"),
    ("media_matches_approved_brief", "فایل پیوست‌شده با بریف رسانهٔ تأییدشده مطابقت دارد؟"),
    ("privacy_and_consent_checked", "حریم خصوصی و رضایت اشخاص/مشتری رعایت شده است؟"),
    ("brand_voice_checked", "محتوا با هویت و لحن برند سازگار است؟"),
    ("proofread_and_formatted", "املاء، نگارش و قالب‌بندی بازبینی شده است؟"),
    ("platform_policy_checked", "قواعد پلتفرم و محدودیت‌های ضداسپم بررسی شده‌اند؟"),
)


def resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / relative


def _validate_final_draft_review_metadata(
    stage_results: list[dict], page_records: list[dict]
) -> None:
    if not stage_results or not isinstance(stage_results[-1], dict):
        raise OperationsError("نتیجه مرحله نهایی برای بررسی بازبینی ادعاها وجود ندارد.")
    final_stage = stage_results[-1]
    gate = final_stage.get("quality_gate")
    review = gate.get("draft_semantic_review") if isinstance(gate, dict) else None
    draft_model = final_stage.get("model")
    review_model = review.get("model") if isinstance(review, dict) else None
    unmapped_count = review.get("unmapped_assertion_count") if isinstance(review, dict) else None
    allowed_models = {PRIMARY_MODEL, FAST_MODEL}
    if (
        not isinstance(review, dict)
        or not isinstance(review.get("status"), str)
        or review.get("status") not in {
            "draft_claims_supported_review_required",
            "no_factual_assertions_review_required",
        }
        or review.get("semantic_entailment_verified") is not False
        or review.get("owner_review_required") is not True
        or type(unmapped_count) is not int
        or unmapped_count != 0
        or review.get("findings") != []
        or review.get("review_method") != "alternate-production-model"
        or not isinstance(draft_model, str)
        or draft_model not in allowed_models
        or not isinstance(review_model, str)
        or review_model not in allowed_models
        or draft_model == review_model
        or final_stage.get("draft_semantic_review_model") != review_model
    ):
        raise OperationsError(
            "بازبینی مدل دوم برای ادعاهای متن نهایی ثبت نشده یا معتبر نیست؛ پیش‌نویس وارد کتابخانه نشد."
        )
    s02_stage = next(
        (stage for stage in stage_results if isinstance(stage, dict) and stage.get("stage_id") == "S02"),
        None,
    )
    s02_gate = s02_stage.get("quality_gate") if isinstance(s02_stage, dict) else None
    expected_page_hash = s02_gate.get("page_snapshot_sha256") if isinstance(s02_gate, dict) else None
    s02_review = s02_gate.get("semantic_review") if isinstance(s02_gate, dict) else None
    try:
        actual_page_hash = research_page_snapshot_sha256(page_records)
    except ValueError as exc:
        raise OperationsError("متن صفحات تحقیق برای کنترل تمامیت معتبر نیست.") from exc
    if (
        not isinstance(expected_page_hash, str)
        or not isinstance(s02_review, dict)
        or s02_review.get("page_snapshot_sha256") != expected_page_hash
        or review.get("page_snapshot_sha256") != expected_page_hash
        or actual_page_hash != expected_page_hash
    ):
        raise OperationsError(
            "متن صفحات تحقیق پس از بازبینی تغییر کرده است؛ پیش‌نویس وارد کتابخانه نشد."
        )
    assertion_count = review.get("assertion_count")
    supported_count = review.get("supported_count")
    if type(assertion_count) is not int or type(supported_count) is not int:
        raise OperationsError("شمارنده‌های بازبینی متن نهایی معتبر نیستند.")
    if review["status"] == "no_factual_assertions_review_required":
        if assertion_count != 0 or supported_count != 0:
            raise OperationsError("وضعیت بدون ادعای factual با نتیجه بازبینی متن نهایی سازگار نیست.")
    elif assertion_count <= 0 or supported_count != assertion_count:
        raise OperationsError("همه ادعاهای متن نهایی از بازبینی مدل دوم عبور نکرده‌اند.")


def _supported_s02_claim_urls(stage_results: list[dict]) -> set[str]:
    """Return only URLs belonging to claims accepted by the second-model review."""
    s02_stages = [
        stage for stage in stage_results
        if isinstance(stage, dict) and stage.get("stage_id") == "S02"
    ]
    if len(s02_stages) != 1:
        raise OperationsError(
            "مرحله تحقیق S02 در سوابق مأموریت یکتا نیست؛ ورود پیش‌نویس مسدود شد."
        )
    stage = s02_stages[0]
    gate = stage.get("quality_gate")
    if not isinstance(gate, dict) or gate.get("status") != "traceable_review_required":
        raise OperationsError(
            "کنترل ردیابی شواهد مرحله تحقیق معتبر نیست؛ پیش‌نویس وارد کتابخانه نشد."
        )
    claim_gate = gate.get("claim_evidence")
    review = gate.get("semantic_review")
    if (
        not isinstance(claim_gate, dict)
        or claim_gate.get("status") != "traceable_review_required"
        or claim_gate.get("semantic_entailment_verified") is not False
        or not isinstance(review, dict)
        or review.get("semantic_entailment_verified") is not False
        or review.get("owner_review_required") is not True
        or review.get("status") not in {
            "not_required", "coverage_review_required", "model_supported_review_required"
        }
    ):
        raise OperationsError(
            "بازبینی معنایی مدل دوم برای مرحله تحقیق ثبت نشده یا معتبر نیست؛ "
            "پیش‌نویس وارد کتابخانه نشد."
        )

    try:
        artifact_path = Path(stage["artifact_path"])
        artifact = artifact_path.read_bytes()
        expected_hash = stage["artifact_sha256"]
    except (KeyError, TypeError, OSError) as exc:
        raise OperationsError(
            "فایل شواهد مرحله تحقیق پیدا نشد؛ ورود پیش‌نویس مسدود شد."
        ) from exc
    if (
        not isinstance(expected_hash, str)
        or len(expected_hash) != 64
        or any(char not in "0123456789abcdef" for char in expected_hash)
        or hashlib.sha256(artifact).hexdigest() != expected_hash
    ):
        raise OperationsError(
            "تمامیت فایل شواهد مرحله تحقیق تأیید نشد؛ پیش‌نویس وارد کتابخانه نشد."
        )
    try:
        artifact_text = artifact.decode("utf-8")
    except UnicodeError as exc:
        raise OperationsError("فایل شواهد مرحله تحقیق UTF-8 معتبر نیست.") from exc

    open_marker = "[[VITRIN_CLAIM_EVIDENCE]]"
    close_marker = "[[/VITRIN_CLAIM_EVIDENCE]]"
    if artifact_text.count(open_marker) != 1 or artifact_text.count(close_marker) != 1:
        raise OperationsError(
            "دفتر شواهد مرحله تحقیق در فایل تأییدشده پیدا نشد؛ پیش‌نویس وارد کتابخانه نشد."
        )
    start = artifact_text.index(open_marker)
    end = artifact_text.index(close_marker)
    close_end = end + len(close_marker)
    if end <= start:
        raise OperationsError("ترتیب نشانگرهای دفتر شواهد معتبر نیست.")
    ledger, error = parse_claim_ledger(artifact_text[start:close_end])
    if error or ledger is None:
        raise OperationsError(
            f"دفتر شواهد مرحله تحقیق قابل‌خواندن نیست: {error or 'ساختار نامعتبر'}"
        )

    if (
        claim_gate.get("claim_count") != len(ledger["claims"])
        or claim_gate.get("traceable_claim_count") != len(ledger["claims"])
        or claim_gate.get("findings") != []
    ):
        raise OperationsError(
            "تعداد یا وضعیت ادعاهای دفتر با نتیجه کنترل ردیابی شواهد سازگار نیست."
        )
    factual_claims = [
        claim for claim in ledger["claims"]
        if isinstance(claim, dict)
        and claim.get("kind") in {"direct_observation", "inference"}
    ]
    review_count = review.get("review_count", 0)
    supported_count = review.get("supported_count", 0)
    if type(review_count) is not int or type(supported_count) is not int:
        raise OperationsError("شمارنده‌های بازبینی معنایی معتبر نیستند.")
    if review["status"] == "not_required":
        if (
            factual_claims
            or review_count != 0
            or supported_count != 0
            or review.get("unlisted_claim_count", 0) != 0
            or review.get("page_count", 0) != 0
        ):
            raise OperationsError(
                "وضعیت بازبینی بدون ادعای factual یا صفحه با دفتر شواهد سازگار نیست."
            )
        return set()
    if review["status"] == "coverage_review_required":
        if (
            factual_claims
            or review_count != 0
            or supported_count != 0
            or review.get("unlisted_claim_count") != 0
            or type(review.get("page_count")) is not int
            or review.get("page_count", 0) <= 0
            or review.get("findings") != []
        ):
            raise OperationsError(
                "بازبینی پوشش صفحات بدون ادعای factual با دفتر شواهد سازگار نیست."
            )
        return set()
    if (
        not factual_claims
        or review_count != len(factual_claims)
        or supported_count != len(factual_claims)
        or review.get("unlisted_claim_count") != 0
        or type(review.get("page_count")) is not int
        or review.get("page_count", 0) <= 0
        or review.get("findings") != []
    ):
        raise OperationsError(
            "بازبینی مدل دوم همه ادعاهای factual را به‌طور کامل پشتیبانی نکرده است."
        )

    supported_urls = {
        normalize_source_url(claim.get("source_url"))
        for claim in factual_claims
    }
    supported_urls.discard("")
    if not supported_urls:
        raise OperationsError(
            "برای ادعاهای factual پشتیبانی‌شده URL معتبر ثبت نشده است."
        )
    return supported_urls


def _eitaayar_media_conversion_note(assets) -> str:
    """Explain documented server-side GIF/WebP conversions before owner approval."""
    extensions = {
        Path(str(
            asset.get("name") or asset.get("path") or asset.get("stored_path") or ""
        )).suffix.lower()
        for asset in (assets or [])
        if isinstance(asset, dict)
    }
    conversions = []
    if ".gif" in extensions:
        conversions.append("GIF به MP4")
    if ".webp" in extensions:
        conversions.append("WEBP به PNG")
    if not conversions:
        return ""
    return (
        "توجه: طبق راهنمای ایتایار، "
        + " و ".join(conversions)
        + " تبدیل می‌شود. پیش‌نمایش، فایل اصلی است و قالب رسانه نهایی ممکن است متفاوت باشد."
    )


def _eitaayar_file_method_ambiguity_note() -> str:
    """Disclose the conflicting method names in the official EitaaYar PDF."""
    return (
        "نکته فنی ارسال رسانه: فهرست متدهای PDF رسمی ایتایار نام sendDocument را آورده، "
        "اما بخش تفصیلی ارسال فایل sendFile را شرح می‌دهد. ویترین فعلاً از sendFile "
        "(بخش تفصیلی) استفاده می‌کند؛ آزمون getMe فقط هویت بات را بررسی می‌کند و "
        "کارکرد مسیر بارگذاری فایل را ثابت نمی‌کند. ارسال فایل با حساب مالک هنوز زنده تأیید نشده است."
    )


_VERIFIED_IMAGE_FORMATS = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/webp": "WEBP",
    "image/gif": "GIF",
}
_MAX_EMBEDDED_PREVIEW_PIXELS = 12_000_000


def _verified_media_preview_payload(asset: dict) -> tuple[Path, bytes, str]:
    """Read a media attachment only after checking its approved manifest."""
    if not isinstance(asset, dict):
        raise ValueError("مشخصات رسانه تأییدشده معتبر نیست.")
    raw_path = asset.get("path") or asset.get("stored_path")
    expected_size = asset.get("size", asset.get("size_bytes"))
    expected_sha256 = asset.get("sha256")
    expected_mime = asset.get("mime_type")
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ValueError("مسیر رسانه در نسخه تأییدشده موجود نیست.")
    if type(expected_size) is not int or expected_size <= 0 or expected_size > 20 * 1024 * 1024:
        raise ValueError("اندازه مرجع رسانه معتبر نیست یا از سقف ۲۰ مگابایت بیشتر است.")
    if (
        not isinstance(expected_sha256, str)
        or len(expected_sha256) != 64
        or any(char not in "0123456789abcdef" for char in expected_sha256)
    ):
        raise ValueError("هش مرجع رسانه معتبر نیست.")
    path = Path(raw_path).expanduser().resolve(strict=True)
    if not path.is_file():
        raise ValueError("رسانه تأییدشده دیگر یک فایل معتبر نیست.")
    payload = path.read_bytes()
    actual_mime = detect_media_mime(path.name, payload)
    if actual_mime is None:
        raise ValueError("قالب یا امضای فایل جزو رسانه‌های مجاز ویترین نیست؛ بازکردن مسدود شد.")
    if expected_mime and actual_mime != expected_mime:
        raise ValueError("قالب واقعی فایل با نوع رسانه ثبت‌شده در نسخه تأییدشده یکسان نیست؛ بازکردن مسدود شد.")
    if len(payload) != expected_size:
        raise ValueError("اندازه فایل با نسخه تأییدشده یکسان نیست؛ پیش‌نمایش مسدود شد.")
    actual_sha256 = hashlib.sha256(payload).hexdigest()
    if not hmac.compare_digest(actual_sha256, expected_sha256):
        raise ValueError("فایل پس از ثبت نسخه تأییدشده تغییر کرده است؛ پیش‌نمایش مسدود شد.")
    return path, payload, actual_mime


def _decode_embedded_image_preview(payload: bytes, mime_type: str):
    """Decode only the first frame of a bounded, signature-verified image."""
    expected_format = _VERIFIED_IMAGE_FORMATS.get(mime_type)
    if expected_format is None:
        raise ValueError("برای این نوع رسانه پیش‌نمایش تصویری داخلی تعریف نشده است.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(payload)) as source:
                if source.format != expected_format:
                    raise ValueError("قالب رمزگشایی‌شده تصویر با نوع رسانه تأییدشده یکسان نیست.")
                width, height = source.size
                if width <= 0 or height <= 0 or width * height > _MAX_EMBEDDED_PREVIEW_PIXELS:
                    raise ValueError(
                        "ابعاد تصویر برای پیش‌نمایش داخلی بیش از حد مجاز است؛ "
                        "حداکثر ۱۲ مگاپیکسل پشتیبانی می‌شود."
                    )
                frame_count = int(getattr(source, "n_frames", 1))
                source.seek(0)
                image = ImageOps.exif_transpose(source).copy()
                image.thumbnail((920, 560), Image.Resampling.LANCZOS)
                image = image.convert("RGBA")
                image.load()
                return image, (width, height), frame_count
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"رمزگشایی تصویر برای پیش‌نمایش امن ناموفق بود: {exc}") from exc


def _refresh_content_tree_status(tree, operations, content_id: str) -> bool:
    """Refresh only the selected draft's QA metadata without reloading editor fields."""
    if not content_id or not tree.exists(content_id):
        return False
    draft = operations.get_content_draft(content_id)
    if draft is None:
        return False
    labels = {
        "draft": "پیش‌نویس",
        "needs_review": "نیازمند بازبینی",
        "passed": "QA موفق",
        "blocked": "مسدود",
    }
    tree.set(content_id, "qa", labels.get(draft["qa_status"], draft["qa_status"]))
    tree.set(content_id, "updated", draft["updated_at"][:16])
    return True


BG = "#F3F6FB"
PANEL = "#FFFFFF"
ACCENT = "#2864E8"
TEXT = "#172238"
MUTED = "#64748B"
BORDER = "#DCE4EF"


class VitrinApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"ویترین | دستیار تولید و مدیریت محتوای کانال — {__version__}")
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        window_width = min(1360, max(980, screen_width - 64))
        window_height = min(900, max(640, screen_height - 72))
        left = max(0, (screen_width - window_width) // 2)
        top = max(0, (screen_height - window_height) // 2)
        self.root.geometry(f"{window_width}x{window_height}+{left}+{top}")
        self.root.minsize(min(980, window_width), min(640, window_height))
        self.root.configure(bg=BG)
        database_path = app_data_dir() / "data" / "vitrin.sqlite3"
        try:
            self.store = Store(database_path)
        except DatabaseIntegrityError as exc:
            messagebox.showwarning(
                "پایگاه داده نیازمند بازیابی",
                f"{exc}\nیک نسخه پشتیبان سالم انتخاب کن. نسخه خراب قبل از بازیابی حفظ می‌شود.",
                parent=self.root,
            )
            source = filedialog.askopenfilename(
                title="انتخاب نسخه پشتیبان سالم ویترین",
                initialdir=str(app_data_dir() / "backups"),
                filetypes=[("Vitrin SQLite backups", "*.sqlite3"), ("All files", "*.*")],
                parent=self.root,
            )
            if not source:
                raise DatabaseIntegrityError("بازیابی لغو شد؛ فایل پایگاه داده خراب حفظ شده است.") from exc
            if not messagebox.askyesno(
                "تأیید بازیابی",
                "داده‌های ثبت‌شده پس از زمان این نسخه پشتیبان ممکن است از دست بروند. "
                "فایل پایگاه داده خراب با نام جداگانه حفظ می‌شود. آیا بازیابی انجام شود؟",
                parent=self.root,
            ):
                raise DatabaseIntegrityError("بازیابی به درخواست مالک لغو شد؛ فایل خراب حفظ شده است.") from exc
            self.store, preserved = Store.recover_from_snapshot(database_path, Path(source))
            messagebox.showinfo(
                "بازیابی انجام شد",
                f"پایگاه داده از نسخه انتخاب‌شده بازیابی شد.\nنسخه خراب حفظ‌شده: {preserved.name}",
                parent=self.root,
            )
        # Remove stale publication-authorization markers left by older previews.
        # This build uses separate diagnostic-only markers and never authorizes sends.
        self.store.set_setting("eitaayar_verified_channel", "")
        self.store.set_setting("eitaayar_verified_revision", "")
        self.store.set_setting("eitaayar_verified_token_sha256", "")
        self.backup_scheduler = BackupScheduler(self.store, app_data_dir() / "backups")
        self._backup_error_shown = False
        self.workflow = WorkflowEngine(self.store)
        self.operations = BusinessOperations(self.store)
        self.operations.reconcile_interrupted_publications()
        self.missions = MissionManager(self.store)
        self.w02_evidence_path = resource_path("docs/reference/W02_Market_Evidence.csv")
        self.w02_import_error = ""
        try:
            self.w02_imported_count = self.operations.import_market_evidence_csv(
                self.w02_evidence_path, version="0.3"
            )
        except OperationsError as exc:
            self.w02_imported_count = 0
            self.w02_import_error = str(exc)
        self.browser = FirefoxProfile.from_store(self.store)
        self._notified_pending = set()
        self._active_approval_popup = None
        self.web_handoff = WebAIHandoff(self.store, app_data_dir() / "deliveries")
        self.groq_ai = GroqAIProvider(self.store, WindowsDPAPISecretStore(app_data_dir() / "secrets" / "groq.key.dpapi"))
        self.mission_executor = GroqMissionExecutor(self.missions, self.groq_ai, app_data_dir() / "deliveries")
        self.eitaayar_token_store = EitaaYarTokenStore(app_data_dir() / "secrets" / "eitaayar.token.dpapi")
        self._api_mission_running = set()
        self._research_running = set()
        self._scheduled_publications_running = set()
        self._publishing_approvals = set()
        self._start_running = False
        self._public_channel_read_running = False
        self._eitaa_connecting = False
        self._eitaa_connect_generation = 0
        self._eitaa_connect_buttons = []
        self._chatgpt_web_running = set()
        self._chatgpt_cancel_events = {}
        self._ai_connection_check_running = False
        self._closing = False
        self.ai_provider_id = self.store.get_setting("ai_web_provider", DEFAULT_AI_PROVIDER)
        # Migrate the previous application-selected defaults to ChatGPT Web.
        # This catalogue intentionally contains only the quality-first free path.
        if self.ai_provider_id not in AI_WEB_PROVIDERS:
            self.ai_provider_id = DEFAULT_AI_PROVIDER
            self.store.set_setting("ai_web_provider", self.ai_provider_id)
        self._style()
        self._build()
        self.refresh()
        if self.w02_import_error:
            messagebox.showwarning("ورود شواهد W02", self.w02_import_error, parent=self.root)
        self.root.after(1000, self._poll_pending_approvals)
        self.root.after(5000, self._scheduled_backup_tick)
        self.root.after(5000, self._poll_due_content_publications)

    def _style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 23, "bold"), foreground=TEXT)
        style.configure("Section.TLabel", font=("Segoe UI", 14, "bold"), foreground=TEXT)
        style.configure("PanelSection.TLabel", background=PANEL, font=("Segoe UI", 14, "bold"), foreground=TEXT)
        style.configure("PanelMuted.TLabel", background=PANEL, foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Muted.TLabel", foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Panel.TLabel", background=PANEL, foreground=TEXT, padding=18,
                         font=("Segoe UI", 11, "bold"))
        style.configure("Panel.TFrame", background=PANEL, relief="solid",
                         borderwidth=1, bordercolor=BORDER)
        style.configure("Metric.TLabel", background=PANEL, foreground=TEXT,
                        font=("Segoe UI", 22, "bold"))
        style.configure("MetricAccent.TLabel", background=PANEL, foreground=ACCENT,
                        font=("Segoe UI", 22, "bold"))
        style.configure("TButton", font=("Segoe UI", 10), padding=(13, 9),
                        background="#E8EEF7", foreground=TEXT, borderwidth=0)
        style.map("TButton", background=[("active", "#DCE6F4"), ("pressed", "#CBD8EA")],
                  foreground=[("disabled", "#94A3B8")])
        style.configure("Accent.TButton", font=("Segoe UI", 11, "bold"),
                        background=ACCENT, foreground="#FFFFFF", padding=(22, 13), borderwidth=0)
        style.map("Accent.TButton", background=[("active", "#1D4ED8"), ("pressed", "#1E40AF")])
        style.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(3, 5, 3, 0))
        style.configure("TNotebook.Tab", background="#E7EDF6", foreground=MUTED,
                        padding=(17, 12), font=("Segoe UI", 10, "bold"), borderwidth=0)
        style.map("TNotebook.Tab",
                  background=[("selected", PANEL), ("active", "#DCE6F4")],
                  foreground=[("selected", ACCENT), ("active", TEXT)])
        style.configure("Treeview", rowheight=38, font=("Segoe UI", 10),
                        background=PANEL, fieldbackground=PANEL, foreground=TEXT,
                        borderwidth=0, relief="flat")
        style.map("Treeview", background=[("selected", "#DBEAFE")],
                  foreground=[("selected", TEXT)])
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                        background="#EDF2F8", foreground="#334155", padding=(10, 10), borderwidth=0)
        style.map("Treeview.Heading", background=[("active", "#E2EAF4")])
        style.configure("TCombobox", padding=10, fieldbackground=PANEL, background=PANEL,
                        foreground=TEXT, arrowcolor=ACCENT)
        style.map("TCombobox", fieldbackground=[("readonly", PANEL)],
                  foreground=[("readonly", TEXT)])
        style.configure("TCheckbutton", background=BG, foreground=TEXT, padding=(5, 6))
        style.map("TCheckbutton", background=[("active", BG)], foreground=[("disabled", MUTED)])
        style.configure("TEntry", padding=(10, 8), fieldbackground=PANEL, foreground=TEXT,
                        bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
        style.map("TEntry", fieldbackground=[("disabled", "#F1F4F8")],
                  foreground=[("disabled", MUTED)])
        style.configure("TProgressbar", troughcolor="#E7EDF5", background=ACCENT,
                        bordercolor="#E7EDF5", lightcolor=ACCENT, darkcolor=ACCENT, thickness=8)
        style.configure("Scope.TCheckbutton", background=PANEL, foreground=TEXT,
                        font=("Segoe UI", 10), padding=(6, 5))
        style.map("Scope.TCheckbutton", background=[("active", PANEL)],
                  foreground=[("disabled", MUTED)])

    def _build(self):
        header = ttk.Frame(self.root, padding=(28, 20))
        header.pack(fill="x")
        ttk.Label(header, text="ویترین", style="Title.TLabel").pack(side="right")
        ttk.Label(header, text="دستیار هوشمند محتوای کانال", style="Muted.TLabel").pack(side="right", padx=14)
        self.health = ttk.Label(header, text="محیط محلی ویترین | نسخه آزمایشی", style="Muted.TLabel")
        self.health.pack(side="left")

        # Only the three owner-facing activities are shown in the main window.
        # Technical workspaces stay internal and are not exposed as navigation.
        self.home = ttk.Frame(self.root, padding=(28, 8, 28, 18))
        self.home.pack(fill="both", expand=True)
        self.tasks = ttk.Frame(self.root, padding=18)
        self.connections = ttk.Frame(self.root, padding=18)
        self.workflow_tab = ttk.Frame(self.root, padding=18)
        self.operations_tab = ttk.Frame(self.root, padding=18)
        self.ai_tab = ttk.Frame(self.root, padding=18)

        self._home_tab()
        self._tasks_tab()
        self._connections_tab()
        self._workflow_tab()
        self._operations_tab()
        self._ai_tab()

    def _home_tab(self):
        intro = ttk.Frame(self.home)
        intro.pack(fill="x", pady=(0, 14))
        ttk.Label(intro, text="امروز چه کاری انجام دهیم؟", style="Title.TLabel").pack(anchor="e")
        ttk.Label(
            intro,
            text="ایده‌پردازی، تحقیق، تولید و بازبینی محتوای کانال؛ انتشار فقط پس از تأیید نهایی تو انجام می‌شود.",
            style="PanelMuted.TLabel", justify="right", wraplength=1080,
        ).pack(anchor="e", pady=(4, 0))

        start_panel = ttk.Frame(self.home, style="Panel.TFrame", padding=16)
        start_panel.pack(fill="x", pady=(0, 14))
        ttk.Label(
            start_panel, text="شروع کار محتوای کانال",
            style="PanelSection.TLabel",
        ).pack(anchor="e")
        ttk.Label(
            start_panel,
            text="ویترین موضوعات و کارهای محتوایی را آماده می‌کند. می‌توانی کل مدیریت محتوا یا فقط تولید محتوا، بازاریابی محتوایی یا تحقیق را انتخاب کنی.",
            style="PanelMuted.TLabel", justify="right", wraplength=1080,
        ).pack(anchor="e", fill="x", pady=(5, 10))
        scope_row = ttk.Frame(start_panel, style="Panel.TFrame")
        scope_row.pack(fill="x")
        scope_options = [
            (key, MISSION_SCOPES[key]) for key in
            ("channel_management", "channel_content", "marketing", "market_research")
        ]
        self._scope_by_label = {label: key for key, label in scope_options}
        self.scope_choice = tk.StringVar(value=MISSION_SCOPES["channel_management"])
        self.scope_combo = ttk.Combobox(
            scope_row, textvariable=self.scope_choice,
            values=[label for _, label in scope_options],
            state="readonly", width=34, justify="right",
        )
        self.scope_combo.pack(side="right", padx=(0, 10))
        self.start_button = ttk.Button(
            scope_row, text="شروع", style="Accent.TButton",
            command=self.start_selected_mission,
        )
        self.start_button.pack(side="right")
        ttk.Button(
            scope_row, text="مشخصات کانال",
            command=self.open_channel_profile,
        ).pack(side="right", padx=6)
        ttk.Label(
            scope_row,
            text="هیچ پیام خصوصی یا پروژه‌ای در این دستیار اجرا نمی‌شود.",
            style="PanelMuted.TLabel", justify="right", wraplength=650,
        ).pack(side="left", padx=10)

        actions = ttk.Frame(self.home)
        actions.pack(fill="x", pady=(0, 14))
        for col in range(3):
            actions.columnconfigure(col, weight=1, uniform="content-actions")

        create = ttk.Frame(actions, style="Panel.TFrame", padding=16)
        create.grid(row=0, column=2, sticky="nsew", padx=(0, 6))
        ttk.Label(create, text="۱. تولید و آماده‌سازی محتوا", style="PanelSection.TLabel").pack(anchor="e")
        ttk.Label(create, text="ایده‌پردازی، نگارش پست، کپشن، عنوان، هشتگ و نسخه‌های مختلف محتوا.",
                  style="PanelMuted.TLabel", justify="right", wraplength=300).pack(anchor="e", fill="x", pady=(8, 4))
        ttk.Label(create, text="همه خروجی‌ها ابتدا به‌صورت پیش‌نویس محلی ذخیره می‌شوند.",
                  style="PanelMuted.TLabel", justify="right", wraplength=300).pack(anchor="e")

        calendar = ttk.Frame(actions, style="Panel.TFrame", padding=16)
        calendar.grid(row=0, column=1, sticky="nsew", padx=6)
        ttk.Label(calendar, text="۲. تقویم محتوایی محلی", style="PanelSection.TLabel").pack(anchor="e")
        ttk.Label(calendar, text="تقویم محتوایی محلی، پیشنهاد موضوعات روزانه و هفتگی و صف پیش‌نویس‌های آماده.",
                  style="PanelMuted.TLabel", justify="right", wraplength=300).pack(anchor="e", fill="x", pady=(8, 4))
        ttk.Label(calendar, text="زمان‌بندی و انتشار ایتایار در این نسخه موقتاً غیرفعال است.",
                  style="PanelMuted.TLabel", justify="right", wraplength=300).pack(anchor="e")

        growth = ttk.Frame(actions, style="Panel.TFrame", padding=16)
        growth.grid(row=0, column=0, sticky="nsew", padx=(6, 0))
        ttk.Label(growth, text="۳. رشد و شناخت مخاطب", style="PanelSection.TLabel").pack(anchor="e")
        ttk.Label(growth, text="تحقیق موضوعی و رقبا، تحلیل بازخورد و پیشنهاد بهبود محتوا و جذب مخاطب.",
                  style="PanelMuted.TLabel", justify="right", wraplength=300).pack(anchor="e", fill="x", pady=(8, 4))
        ttk.Label(growth, text="بدون خواندن پیام خصوصی یا ارسال پیام به کاربران.",
                  style="PanelMuted.TLabel", justify="right", wraplength=300).pack(anchor="e")

        connect_panel = ttk.Frame(self.home, style="Panel.TFrame", padding=16)
        connect_panel.pack(fill="x", pady=(0, 12))
        ttk.Label(connect_panel, text="اتصال مرورگر به ایتا (ورود دستی)", style="PanelSection.TLabel").pack(anchor="e")
        ttk.Label(
            connect_panel,
            text="این دکمه فقط Firefox را با نمایه انتخاب‌شده باز می‌کند تا خودت وارد ایتا شوی؛ بازشدن مرورگر به‌تنهایی محتوایی تولید یا منتشر نمی‌کند. برای دریافت پست‌های عمومی از دکمه «خواندن پست‌های عمومی» و برای شروع تولید محتوا از دکمه «شروع» بالای صفحه استفاده کن. ویترین فقط وضعیت صفحه و عنوان کانال را بررسی می‌کند؛ پیام خصوصی یا متن پیام‌ها خوانده نمی‌شود.",
            style="PanelMuted.TLabel", justify="right", wraplength=1080,
        ).pack(anchor="e", fill="x", pady=(5, 10))
        connect_actions = ttk.Frame(connect_panel, style="Panel.TFrame")
        connect_actions.pack(fill="x")
        self.home_eitaa_connect_button = ttk.Button(
            connect_actions, text="باز کردن ایتا وب",
            command=self.start_eitaa_automation, style="Accent.TButton",
        )
        self.home_eitaa_connect_button.pack(side="right", padx=4)
        self._eitaa_connect_buttons.append(self.home_eitaa_connect_button)
        ttk.Button(
            connect_actions, text="بررسی وضعیت صفحه",
            command=self.verify_eitaa_channel_connection,
        ).pack(side="right", padx=4)
        ttk.Button(
            connect_actions, text="خواندن پست‌های عمومی",
            command=self.open_public_channel_overview,
        ).pack(side="right", padx=4)
        ttk.Button(
            connect_actions, text="تنظیم هوش مصنوعی",
            command=self.show_ai_settings,
        ).pack(side="left", padx=4)
        self.home_channel_connection_status = ttk.Label(
            connect_panel, text="وضعیت: هنوز اتصال کنترل‌شده ایتا برقرار نشده است.",
            style="PanelMuted.TLabel", justify="right", wraplength=1080,
        )
        self.home_channel_connection_status.pack(anchor="e", fill="x", pady=(10, 0))

        status = ttk.Frame(self.home, style="Panel.TFrame", padding=12)
        status.pack(fill="x", pady=(0, 12))
        status_row = ttk.Frame(status, style="Panel.TFrame")
        status_row.pack(fill="x")
        self.mission_status = ttk.Label(
            status_row,
            text="وضعیت: آماده مدیریت محتوای کانال؛ اتصال هوش مصنوعی باید جداگانه آزموده شود.",
            style="PanelMuted.TLabel", justify="right", wraplength=1080,
        )
        self.mission_status.pack(side="right", fill="x", expand=True)
        self.mission_progress = ttk.Progressbar(
            status_row, mode="indeterminate", length=150, style="TProgressbar"
        )
        self.mission_progress.pack(side="left", padx=(10, 0))
        self.chatgpt_stop_button = ttk.Button(
            status_row, text="توقف", command=self.cancel_chatgpt_web_execution, state="disabled"
        )
        self.chatgpt_stop_button.pack(side="left", padx=(8, 0))

        deliveries = ttk.Frame(self.home, style="Panel.TFrame", padding=12)
        deliveries.pack(fill="both", expand=True)
        delivery_header = ttk.Frame(deliveries, style="Panel.TFrame")
        delivery_header.pack(fill="x", pady=(0, 8))
        ttk.Label(delivery_header, text="محتوا و خروجی‌ها", style="PanelSection.TLabel").pack(side="right")
        ttk.Button(delivery_header, text="ثبت پاسخ هوش مصنوعی",
                   command=self.import_web_ai_response).pack(side="left", padx=3)
        ttk.Button(delivery_header, text="کتابخانه محتوا و تقویم",
                   command=self.open_content_library).pack(side="left", padx=3)
        ttk.Button(delivery_header, text="بازنویسی خروجی",
                   command=self.request_mission_revision).pack(side="left", padx=3)
        ttk.Button(delivery_header, text="اجرای AI با API متصل‌شده",
                   command=self.execute_selected_mission_with_groq,
                   style="Accent.TButton").pack(side="left", padx=3)
        ttk.Button(delivery_header, text="تولید با مستندات مرجع",
                   command=self.open_content_reference_intake).pack(side="left", padx=3)
        self.mission_tree = ttk.Treeview(
            deliveries, columns=("status", "created", "title"), show="headings", height=5,
        )
        for key, label, width in (
            ("status", "وضعیت", 180), ("created", "زمان", 170), ("title", "محتوای تولیدشده", 680),
        ):
            self.mission_tree.heading(key, text=label)
            self.mission_tree.column(key, width=width, anchor="e")
        self.mission_tree.pack(fill="both", expand=True)
        self.mission_tree.bind("<<TreeviewSelect>>", self.show_mission_detail)
        self.mission_detail = ttk.Label(
            deliveries, text="هنوز محتوایی ثبت نشده است.", style="PanelMuted.TLabel",
            justify="right", wraplength=1080,
        )
        self.mission_detail.pack(anchor="e", fill="x", pady=(8, 0))

        footer = ttk.Frame(self.home)
        footer.pack(fill="x", pady=(8, 0))
        self.backup_status = ttk.Label(footer, text="", style="PanelMuted.TLabel")
        self.backup_status.pack(side="right")
        ttk.Button(
            footer, text="تنظیم اتصال ایتایار",
            command=self.show_eitaayar_settings, style="Accent.TButton",
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            footer, text="تنظیم هوش مصنوعی", command=self.show_ai_settings,
        ).pack(side="left")

    def show_ai_settings(self):
        self.home.pack_forget()
        self.ai_tab.pack(fill="both", expand=True)
        self.settings_notebook.select(self.ai_services_tab)

    def show_eitaayar_settings(self):
        self.home.pack_forget()
        self.ai_tab.pack(fill="both", expand=True)
        self.settings_notebook.select(self.eitaayar_tab)

    def show_home(self):
        self.ai_tab.pack_forget()
        self.home.pack(fill="both", expand=True)

    def start_selected_mission(self):
        if self._start_running:
            return
        scope = self._scope_by_label.get(self.scope_choice.get(), "channel_management")
        if scope == "channel_management":
            self.start_button.configure(state="disabled")
            try:
                self.start_content_cycle()
            finally:
                self._sync_mission_activity()
            return
        self._start_running = True
        self.start_button.configure(state="disabled")
        try:
            active = next(
                (
                    item for item in self.missions.list_runs()
                    if item["scope"] == scope
                    and item["status"] in {"waiting_for_executor", "waiting_for_web_response"}
                ),
                None,
            )
            if active:
                mission_id = active["id"]
                self.refresh_missions()
                if self.mission_tree.exists(mission_id):
                    self.mission_tree.selection_set(mission_id)
                    self.mission_tree.focus(mission_id)
                    self.show_mission_detail()
                if active["status"] == "waiting_for_executor":
                    if self.groq_ai.is_ready():
                        self.execute_selected_mission_with_groq(mission_id)
                    else:
                        self._collect_public_research_before_approval(mission_id, for_groq=False)
                else:
                    if self._chatgpt_web_auto_send_enabled():
                        self._dispatch_mission(mission_id)
                    else:
                        # Re-enter the normal dispatcher so manual mode opens the
                        # official ChatGPT page and copies the exact prompt instead
                        # of leaving a waiting mission with no visible next action.
                        self._dispatch_mission(mission_id)
                return

            try:
                mission_id = self.missions.create(
                    scope=scope, brief=self.operations.channel_profile_brief()
                )
            except (MissionError, OSError) as exc:
                messagebox.showerror("شروع اجرا ناموفق بود", str(exc), parent=self.root)
                return
            self.refresh_missions()
            self.refresh()
            if self.mission_tree.exists(mission_id):
                self.mission_tree.selection_set(mission_id)
                self.mission_tree.focus(mission_id)
                self.show_mission_detail()

            if self.groq_ai.is_ready():
                self.execute_selected_mission_with_groq(mission_id)
            else:
                self._collect_public_research_before_approval(mission_id, for_groq=False)
        finally:
            self._start_running = False
            self._sync_mission_activity()


    def _collect_public_research_before_approval(self, mission_id: str, *, for_groq: bool = True) -> None:
        """Collect public search snippets through a DNS-pinned, no-redirect HTTPS client."""
        if mission_id in self._research_running:
            return
        if not for_groq and getattr(self, "ai_provider_id", DEFAULT_AI_PROVIDER) == DEFAULT_AI_PROVIDER:
            if not self._confirm_chatgpt_web_auto_send_for_first_run(mission_id):
                # Declining automatic submission means no background browser
                # research either; move directly to the clearly labeled manual
                # ChatGPT handoff instead of opening Firefox without explanation.
                self._dispatch_mission(mission_id)
                return
        try:
            mission = self.missions.get(mission_id)
            if mission is None:
                raise ResearchError("مأموریت برای تحقیق عمومی پیدا نشد.")
            # Read SQLite-backed mission/profile data on Tk's owner thread.
            # The worker below receives only immutable query strings.
            queries = build_channel_research_queries(
                self.operations.get_channel_profile(), scope=mission["scope"]
            )
        except Exception as exc:
            self.mission_status.configure(text=f"آماده‌سازی تحقیق عمومی ناموفق بود: {exc}")
            messagebox.showerror("آماده‌سازی تحقیق ناموفق بود", str(exc), parent=self.root)
            return
        self._research_running.add(mission_id)
        self._sync_mission_activity()
        self.mission_status.configure(
            text="در حال دریافت سرنخ‌های عمومی با اتصال HTTPS محدودشده؛ بدون بازکردن صفحات نتیجه در Firefox…"
        )

        def worker():
            sources = []
            pages = []
            error = None
            try:
                sources = collect_market_research_pinned(queries)
            except Exception as exc:
                error = str(exc)
                sources = []

            def finish_collection():
                self._research_running.discard(mission_id)
                self._sync_mission_activity()
                count, save_error = persist_research_results(self.missions, mission_id, sources, pages)
                if save_error:
                    self.mission_status.configure(
                        text="ثبت امن منابع تحقیق ناموفق بود؛ اجرای AI برای جلوگیری از استفاده از داده قدیمی متوقف شد."
                    )
                    messagebox.showerror(
                        "ثبت منابع ناموفق بود",
                        f"{save_error}\\n\\nبرای جلوگیری از ارسال منابع قدیمی یا ناقص به هوش مصنوعی، این مأموریت اجرا نشد.",
                        parent=self.root,
                    )
                    return
                if error:
                    self.mission_status.configure(
                        text="تحقیق عمومی امن در دسترس نیست؛ منابع قبلی پاک شدند و مدل باید کمبود شواهد را صریح اعلام کند."
                    )
                    messagebox.showwarning(
                        "تحقیق بازار در دسترس نیست",
                        f"{error}\\n\\nمأموریت بدون منبع زنده و با اعلام صریح کمبود شواهد ادامه می‌یابد.",
                        parent=self.root,
                    )
                else:
                    self.mission_status.configure(
                        text=f"{count} سرنخ عمومی از جست‌وجوی HTTPS محدودشده ثبت شد؛ صفحات نتیجه و منابع بیرونی باز نشده‌اند."
                    )
                if for_groq:
                    self.execute_selected_mission_with_groq(mission_id, _research_ready=True)
                else:
                    self._dispatch_mission(mission_id)

            try:
                self.root.after(0, finish_collection)
            except tk.TclError:
                self._research_running.discard(mission_id)
                self._sync_mission_activity()

        try:
            threading.Thread(
                target=worker, name=f"Vitrin-Public-Research-{mission_id[:8]}", daemon=True
            ).start()
        except RuntimeError as exc:
            self._research_running.discard(mission_id)
            self._sync_mission_activity()
            self.mission_status.configure(text=f"شروع تحقیق عمومی ناموفق بود: {exc}")
            messagebox.showerror("شروع تحقیق ناموفق بود", str(exc), parent=self.root)

    def _open_worker_groq_provider(self):
        """Create a worker-owned SQLite connection for background Groq work."""
        worker_store = Store(self.store.path)
        try:
            worker_provider = GroqAIProvider(
                worker_store,
                WindowsDPAPISecretStore(self.groq_ai.secret_store.path),
                timeout=getattr(self.groq_ai, "timeout", 90.0),
            )
        except Exception:
            worker_store.close()
            raise
        return worker_store, worker_provider

    def execute_selected_mission_with_groq(self, mission_id: str | None = None, _research_ready: bool = False):
        selected = self.mission_tree.selection()
        if mission_id is None and not selected:
            messagebox.showinfo("انتخاب مأموریت", "ابتدا یک مأموریت در انتظار اجرا را انتخاب کن.", parent=self.root)
            return
        mission_id = mission_id or selected[0]
        mission = self.missions.get(mission_id)
        if not mission:
            messagebox.showwarning("وضعیت مأموریت", "مأموریت انتخاب‌شده پیدا نشد.", parent=self.root)
            return
        if mission["scope"] not in SUPPORTED_MISSION_SCOPES:
            messagebox.showwarning(
                "خارج از دامنه ویترین",
                "این مأموریت قدیمی خارج از دامنه فعلی محتوای کانال است و اجرا نخواهد شد.",
                parent=self.root,
            )
            return
        if mission["status"] != "waiting_for_executor":
            messagebox.showwarning("وضعیت مأموریت", "فقط مأموریت‌های در صف اجرا از این مسیر قابل اجرا هستند.", parent=self.root)
            return
        if mission_id in self._api_mission_running:
            messagebox.showinfo("در حال اجرا", "این مأموریت هم‌اکنون در حال اجراست.", parent=self.root)
            return
        if mission["scope"] in {
            "channel_management", "channel_content", "marketing", "market_research"
        } and not _research_ready:
            self._collect_public_research_before_approval(mission_id, for_groq=True)
            return
        try:
            approval_manifest = self.mission_executor.build_approval_manifest(mission_id)
        except MissionExecutionError as exc:
            messagebox.showwarning("اجرای API مسدود است", str(exc), parent=self.root)
            return
        manifest_digest = hashlib.sha256(approval_manifest.encode("utf-8")).hexdigest()

        # Groq use is already gated by the owner's explicit provider/privacy
        # consent in settings. Internal mission planning and execution must not
        # ask for a second approval; only outward channel publication has an
        # item-specific owner approval gate.
        self._api_mission_running.add(mission_id)
        self._sync_mission_activity()
        self.mission_status.configure(text="مجوزهای سرویس قبلاً ثبت شده‌اند؛ اجرای مراحل داخلی مأموریت آغاز شد…")

        output_root = self.mission_executor.output_root

        def worker():
            worker_store = None
            try:
                worker_store, worker_provider = self._open_worker_groq_provider()
                worker_missions = MissionManager(worker_store)
                worker_executor = GroqMissionExecutor(
                    worker_missions, worker_provider, output_root
                )

                def report_stage(index, total, title, status):
                    labels = {
                        "running": "در حال اجرا",
                        "completed": "تکمیل شد",
                        "failed": "ناموفق",
                    }
                    message = f"مرحله {index} از {total}: {title} — {labels.get(status, status)}"
                    try:
                        self.root.after(0, lambda value=message: self.mission_status.configure(text=value))
                    except tk.TclError:
                        pass

                result = worker_executor.execute(
                    mission_id,
                    approved_scope_sha256=manifest_digest,
                    progress_callback=report_stage,
                )
                error = None
            except Exception as exc:
                result = None
                error = str(exc)
            finally:
                if worker_store is not None:
                    try:
                        worker_store.close()
                    except Exception:
                        pass

            def finish():
                self._api_mission_running.discard(mission_id)
                self._sync_mission_activity()
                self.refresh_missions()
                self.refresh()
                if error:
                    self.mission_status.configure(text=f"اجرای API انجام نشد: {error}")
                    messagebox.showwarning("اجرای مأموریت متوقف شد", error, parent=self.root)
                else:
                    try:
                        draft_id = self._save_delivery_to_content_library(mission_id, result)
                        draft_note = f"\n\nشناسه پیش‌نویس کتابخانه محتوا: {draft_id}"
                    except (OperationsError, OSError, KeyError, ValueError) as exc:
                        draft_note = f"\n\nذخیره در کتابخانه محتوا انجام نشد: {exc}"
                    self.mission_status.configure(text=f"اجرای {result['stage_count']} مرحله پایان یافت؛ خروجی نهایی برای بازبینی آماده است. ادعاها و منابع باید راستی‌آزمایی شوند.")
                    messagebox.showinfo(
                        "خروجی آماده بازبینی است",
                        f"فایل خروجی:\n{result['artifact_path']}\n\n"
                        f"مدل: {result['model']}\n"
                        f"SHA-256: {result['artifact_sha256']}"
                        + draft_note + "\n\n"
                        "این خروجی پیش‌نویس است و راستی‌آزمایی مستقل نشده. منابع و ادعاها را قبل از استفاده بررسی کن. هیچ پیام خصوصی خوانده یا اقدامی بیرونی انجام نشده است.",
                        parent=self.root,
                    )
            try:
                self.root.after(0, finish)
            except tk.TclError:
                pass

        try:
            threading.Thread(
                target=worker, name=f"Vitrin-Groq-Mission-{mission_id[:8]}", daemon=True
            ).start()
        except RuntimeError as exc:
            self._api_mission_running.discard(mission_id)
            self._sync_mission_activity()
            self.mission_status.configure(text=f"شروع اجرای Groq ناموفق بود: {exc}")
            messagebox.showerror("شروع اجرای مأموریت ناموفق بود", str(exc), parent=self.root)

    def request_mission_revision(self):
        selected = self.mission_tree.selection()
        if not selected:
            messagebox.showinfo("انتخاب تحویل", "ابتدا مأموریت تحویل‌شده را انتخاب کن.", parent=self.root)
            return
        parent = self.missions.get(selected[0])
        if not parent or parent["status"] != "completed":
            messagebox.showwarning("تحویل آماده نیست", "فقط مأموریتی که خروجی آن تحویل شده قابل اصلاح است.", parent=self.root)
            return
        window = tk.Toplevel(self.root)
        window.title("بازخورد و اصلاح خروجی")
        window.geometry("720x480")
        window.minsize(600, 400)
        window.configure(bg=BG)
        window.transient(self.root)
        ttk.Label(window, text="چه چیزی باید اصلاح شود؟", style="Title.TLabel").pack(
            anchor="e", padx=18, pady=(18, 8)
        )
        ttk.Label(
            window,
            text="ویترین نسخه تحویل قبلی و مستندات اصلی را به عامل می‌دهد و یک نسخه اصلاحی مستقل می‌سازد.",
            style="Muted.TLabel", justify="right", wraplength=660,
        ).pack(anchor="e", padx=18, pady=(0, 12))
        feedback = tk.Text(
            window, height=12, wrap="word", bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="solid", bd=1, padx=12, pady=10, font=("Segoe UI", 10),
        )
        feedback.pack(fill="both", expand=True, padx=18, pady=8)
        def submit():
            value = feedback.get("1.0", "end").strip()
            if not value:
                messagebox.showwarning("بازخورد لازم است", "توضیح اصلاحات را وارد کن.", parent=window)
                return
            try:
                revised_id = self.missions.create_revision(parent["id"], value)
            except (MissionError, OSError) as exc:
                messagebox.showerror("ساخت نسخه اصلاحی ناموفق بود", str(exc), parent=window)
                return
            window.destroy()
            self.refresh_missions()
            if self._dispatch_mission(revised_id):
                self.mission_status.configure(text="نسخه اصلاحی ساخته شد و اجرای آن در پس‌زمینه آغاز شد.")
            else:
                messagebox.showinfo(
                    "نسخه اصلاحی در صف امن",
                    "بازخورد و نسخه قبلی ثبت شدند. برای اجرای اصلاحات، اتصال مجاز هوش مصنوعی را آزمایش کن.",
                    parent=self.root,
                )
        ttk.Button(window, text="ساخت نسخه اصلاحی و اجرا", command=submit,
                   style="Accent.TButton").pack(pady=14)


    def _chatgpt_web_auto_send_enabled(self) -> bool:
        return self.store.get_setting("chatgpt_web_auto_send", "0") == "1"

    def _save_chatgpt_web_auto_send_consent(self):
        enabled = bool(self.chatgpt_web_auto_send_var.get())
        if enabled:
            accepted = messagebox.askyesno(
                "اجازه اجرای خودکار با ChatGPT Web",
                "با فعال‌سازی این گزینه، ویترین متن مأموریت، مشخصات کانال، شواهد عمومی "
                "و متن استخراج‌شده از مستنداتی را که خودت انتخاب کرده‌ای، از طریق صفحه قابل‌مشاهده "
                "به حساب ChatGPT واردشده در Firefox ارسال می‌کند و پاسخ همان مأموریت را می‌خواند.\n\n"
                "رمز، کوکی یا اطلاعات ورود مرورگر خوانده نمی‌شود. ویترین پیام خصوصی ایتا را نمی‌خواند؛ "
                "اما متن هر سندی که خودت به مأموریت پیوست می‌کنی ارسال می‌شود. پیش از انتخاب، اطلاعات محرمانه و شخصی را حذف کن. "
                "پاسخ فقط پیش‌نویس محلی است؛ انتشار به‌صورت جداگانه و فقط با تأیید نهایی مالک انجام می‌شود.\n\n"
                "این اجازه برای مأموریت‌های بعدی ذخیره شود؟",
                parent=self.root,
            )
            if not accepted:
                self.chatgpt_web_auto_send_var.set(False)
                return
        self.store.set_setting("chatgpt_web_auto_send", "1" if enabled else "0")
        if not enabled:
            for cancel_event in getattr(self, "_chatgpt_cancel_events", {}).values():
                cancel_event.set()
        if hasattr(self, "chatgpt_web_consent_status"):
            self.chatgpt_web_consent_status.configure(
                text=(
                    "اجرای خودکار فعال است؛ هر مأموریت داخلی از حساب ChatGPT واردشده استفاده می‌کند."
                    if enabled else
                    "اجرای خودکار خاموش است؛ ارسال پرامپت و ثبت پاسخ به روش دستی انجام می‌شود."
                )
            )

    def _sync_mission_activity(self) -> None:
        """Keep the main action and progress indicator in sync with all background work."""
        active = any((
            bool(getattr(self, "_chatgpt_web_running", set())),
            bool(getattr(self, "_research_running", set())),
            bool(getattr(self, "_api_mission_running", set())),
            bool(getattr(self, "_public_channel_read_running", False)),
        ))
        progress = getattr(self, "mission_progress", None)
        start_button = getattr(self, "start_button", None)
        stop_button = getattr(self, "chatgpt_stop_button", None)
        if progress is not None:
            try:
                progress.start(12) if active else progress.stop()
            except tk.TclError:
                pass
        if start_button is not None:
            try:
                start_button.configure(state="disabled" if active else "normal")
            except tk.TclError:
                pass
        if stop_button is not None:
            try:
                stop_button.configure(
                    state="normal" if getattr(self, "_chatgpt_web_running", set()) else "disabled"
                )
            except tk.TclError:
                pass

    def _set_chatgpt_busy(self, busy: bool) -> None:
        # The running set is the source of truth; busy is retained for compatibility.
        self._sync_mission_activity()

    def cancel_chatgpt_web_execution(self) -> None:
        events = tuple(getattr(self, "_chatgpt_cancel_events", {}).values())
        if not events:
            return
        for event in events:
            event.set()
        self.mission_status.configure(
            text="درخواست توقف ثبت شد؛ پس از پایان درخواست جاری Firefox، اجرای ChatGPT متوقف می‌شود…"
        )
        if hasattr(self, "chatgpt_stop_button"):
            self.chatgpt_stop_button.configure(state="disabled")

    def _start_chatgpt_web_execution(self, mission_id: str, prompt: str) -> None:
        if mission_id in getattr(self, "_chatgpt_web_running", set()):
            self.mission_status.configure(text="این مأموریت هم‌اکنون در ChatGPT در حال اجراست.")
            return
        self._chatgpt_web_running.add(mission_id)
        cancel_event = threading.Event()
        self._chatgpt_cancel_events[mission_id] = cancel_event
        self._set_chatgpt_busy(True)
        self.mission_status.configure(
            text="در حال اتصال به حساب ChatGPT در Firefox و آماده‌سازی ارسال مأموریت…"
        )

        def report(message: str) -> None:
            if self._closing:
                return
            try:
                self.root.after(
                    0, lambda value=message: self.mission_status.configure(text=value)
                )
            except tk.TclError:
                pass

        def worker():
            response = None
            error = None
            try:
                response = ChatGPTWebAutomation(self.browser).run(
                    prompt,
                    cancel_event=cancel_event,
                    progress_callback=report,
                )
            except Exception as exc:
                error = exc

            def finish():
                self._chatgpt_web_running.discard(mission_id)
                self._chatgpt_cancel_events.pop(mission_id, None)
                if self._closing:
                    return
                self._set_chatgpt_busy(bool(self._chatgpt_web_running))
                self.refresh_missions()
                self.refresh()
                if error is not None:
                    # A reservation is released only when the automation proves
                    # the send command was never issued. After a click/ambiguous
                    # outcome the marker remains to prevent duplicate submission.
                    retry_safe = False
                    if isinstance(error, ChatGPTSubmissionNotAttempted):
                        try:
                            retry_safe = self.missions.release_chatgpt_submission_attempt(mission_id)
                        except MissionError:
                            retry_safe = False
                    # Preserve a usable manual fallback when the live ChatGPT DOM
                    # differs from the selectors supported by this build.
                    prompt_copied = False
                    try:
                        self.root.clipboard_clear()
                        self.root.clipboard_append(prompt)
                        prompt_copied = True
                    except tk.TclError:
                        pass
                    fallback_note = (
                        "پرامپت همین مأموریت در حافظه موقت کپی شد؛ می‌توانی آن را در صفحه رسمی ChatGPT دستی جای‌گذاری کنی. "
                        if prompt_copied else
                        "کپی خودکار پرامپت ممکن نشد؛ متن مأموریت در ویترین باقی مانده و می‌توانی آن را از جزئیات مأموریت برداری. "
                    )
                    if isinstance(error, ChatGPTLoginRequired):
                        message = (
                            "ورود به ChatGPT لازم است. در Firefox فقط خودت وارد حساب شو. "
                            + (
                                "چون هیچ متنی ارسال نشده، پس از ورود می‌توانی دوباره «شروع» را بزنی.\n\n"
                                if retry_safe else
                                "وضعیت رزرو ارسال قابل آزادسازی نیست؛ پیش از هر تلاش تازه، گفت‌وگو را دستی بررسی کن.\n\n"
                            )
                            + fallback_note
                        )
                        self.mission_status.configure(text=message)
                        messagebox.showinfo("ورود به ChatGPT", message, parent=self.root)
                    elif isinstance(error, ChatGPTSubmissionNotAttempted):
                        message = (
                            f"{error}\n\nهیچ متنی به ChatGPT ارسال نشده است. "
                            + (
                                "پس از اصلاح مشکل می‌توانی مأموریت را دوباره با «شروع» اجرا کنی. "
                                if retry_safe else
                                "رزرو قبلی قابل آزادسازی نبود؛ برای جلوگیری از تکرار، وضعیت را دستی بررسی کن. "
                            )
                            + fallback_note
                        )
                        self.mission_status.configure(text="ارسال انجام نشد؛ مأموریت برای تلاش دوباره یا مسیر دستی آماده است.")
                        messagebox.showwarning("ارسال ChatGPT انجام نشد", message, parent=self.root)
                    elif isinstance(error, ChatGPTPageUnsupported):
                        message = (
                            f"{error}\n\nفرمان ارسال اجرا شده یا نتیجه آن قطعی نیست؛ "
                            "پیش از هر ارسال مجدد، گفت‌وگوی ChatGPT را بررسی کن. "
                            + fallback_note
                        )
                        self.mission_status.configure(text="تعامل خودکار با صفحه ChatGPT ممکن نشد؛ مسیر دستی در دسترس است.")
                        messagebox.showwarning("تعامل ChatGPT نیازمند بررسی", message, parent=self.root)
                    else:
                        self.mission_status.configure(text=f"اجرای ChatGPT کامل نشد: {error}")
                        messagebox.showwarning(
                            "اجرای مأموریت متوقف شد",
                            f"{error}\n\nوضعیت ارسال ممکن است نامشخص باشد؛ پیش از هر ارسال مجدد، گفت‌وگوی باز ChatGPT را بررسی کن. "
                            f"{fallback_note}مأموریت در سوابق باقی مانده و انتشار کانال انجام نشده است.",
                            parent=self.root,
                        )
                    return
                try:
                    # SQLite-backed handoff and library writes must stay on Tk's owner thread.
                    delivery = self.web_handoff.deliver(mission_id, response)
                    draft_id = self._save_delivery_to_content_library(mission_id, delivery)
                    note = f"\nشناسه پیش‌نویس کتابخانه محتوا: {draft_id}"
                except (WebAIHandoffError, MissionError, OperationsError, OSError, KeyError, ValueError) as exc:
                    self.mission_status.configure(text=f"پاسخ دریافت شد، اما ثبت امن آن ناموفق بود: {exc}")
                    messagebox.showerror("ثبت پاسخ ناموفق بود", str(exc), parent=self.root)
                    return
                self.mission_status.configure(
                    text="پاسخ ChatGPT دریافت و ثبت شد؛ خروجی به‌صورت پیش‌نویس ذخیره شد و هنوز منتشر نشده است."
                )
                messagebox.showinfo(
                    "پیش‌نویس آماده بازبینی است",
                    f"پاسخ همان مأموریت از صفحه ChatGPT دریافت شد و فایل تحویل ثبت شد.\n"
                    f"SHA-256: {delivery['artifact_sha256']}{note}\n\n"
                    "این خروجی پیش‌نویس است؛ منابع و ادعاها را بررسی کن. هیچ پستی منتشر نشده است.",
                    parent=self.root,
                )

            try:
                self.root.after(0, finish)
            except tk.TclError:
                self._chatgpt_web_running.discard(mission_id)
                self._chatgpt_cancel_events.pop(mission_id, None)

        try:
            threading.Thread(
                target=worker,
                name=f"Vitrin-ChatGPT-{mission_id[:8]}",
                daemon=True,
            ).start()
        except RuntimeError as exc:
            self._chatgpt_web_running.discard(mission_id)
            self._chatgpt_cancel_events.pop(mission_id, None)
            self._set_chatgpt_busy(bool(self._chatgpt_web_running))
            retry_safe = False
            try:
                retry_safe = self.missions.release_chatgpt_submission_attempt(mission_id)
            except MissionError:
                retry_safe = False
            prompt_copied = False
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(prompt)
                prompt_copied = True
            except (tk.TclError, AttributeError):
                pass
            message = (
                f"شروع پردازش پس‌زمینه ChatGPT ناموفق بود: {exc}\n\n"
                + ("هیچ متنی ارسال نشد و می‌توانی پس از رفع مشکل دوباره «شروع» را بزنی. "
                   if retry_safe else
                   "رزرو تلاش قبلی قابل آزادسازی نیست؛ پیش از هر ارسال تازه، گفت‌وگو را بررسی کن. ")
                + ("پرامپت مأموریت در حافظه موقت کپی شد." if prompt_copied else
                   "متن مأموریت در سوابق باقی مانده است؛ آن را از جزئیات مأموریت بردار.")
            )
            self.mission_status.configure(text=message)
            messagebox.showwarning("شروع اجرای ChatGPT ناموفق بود", message, parent=self.root)

    def check_chatgpt_web_connection(self) -> None:
        if self._ai_connection_check_running:
            return
        self._ai_connection_check_running = True
        self.ai_status.configure(
            text="در حال بازکردن Firefox، بررسی نمایه امن و تشخیص کادر گفت‌وگوی واقعی ChatGPT…"
        )

        def worker():
            try:
                state = ChatGPTWebAutomation(self.browser).inspect_session()
                detail = (
                    "اتصال حساب ChatGPT آماده است؛ کادر گفت‌وگو در نمایه امن Firefox شناسایی شد. "
                    "هنوز هیچ متنی ارسال نشده است."
                )
                error = None
            except Exception as exc:
                detail = str(exc)
                error = exc

            def finish():
                self._ai_connection_check_running = False
                if self._closing:
                    return
                self.ai_status.configure(
                    text=("اتصال حساب تأیید شد — " if error is None else "اتصال حساب تأیید نشد — ")
                    + detail
                )

            try:
                self.root.after(0, finish)
            except tk.TclError:
                self._ai_connection_check_running = False

        try:
            threading.Thread(
                target=worker, name="Vitrin-ChatGPT-Connection", daemon=True
            ).start()
        except RuntimeError as exc:
            self._ai_connection_check_running = False
            self.ai_status.configure(text=f"شروع آزمون اتصال ChatGPT ناموفق بود: {exc}")

    def _confirm_chatgpt_web_auto_send_for_first_run(self, mission_id: str | None = None) -> bool:
        """Ask for explicit consent before browser research starts on the first mission."""
        decisions = getattr(self, "_chatgpt_first_run_consent_decisions", None)
        if decisions is None:
            decisions = {}
            self._chatgpt_first_run_consent_decisions = decisions
        if self._chatgpt_web_auto_send_enabled():
            if mission_id:
                decisions[mission_id] = True
            return True
        if mission_id and mission_id in decisions:
            return bool(decisions[mission_id])
        accepted = messagebox.askyesno(
            "اجازه اجرای خودکار با ChatGPT Web",
            "برای اجرای خودکار مأموریت، ویترین متن مأموریت، مشخصات کانال، شواهد عمومی "
            "و متن اسناد انتخابی را از طریق صفحه قابل‌مشاهده به حساب ChatGPT واردشده "
            "در Firefox می‌فرستد و پاسخ همان مأموریت را دریافت می‌کند.\n\n"
            "ورود به حساب را خودت انجام می‌دهی؛ ویترین رمز، کوکی یا داده پنهان مرورگر را نمی‌خواند. "
            "اطلاعات محرمانه یا شخصی را در مأموریت یا اسناد انتخابی قرار نده. پاسخ فقط پیش‌نویس است "
            "و انتشار ایتایار فقط پس از تأیید مقصد در پنل و تأیید نهایی هر پست انجام می‌شود.\n\n"
            "آیا این اجازه را برای مأموریت‌های بعدی ذخیره می‌کنی؟",
            parent=self.root,
        )
        if mission_id:
            decisions[mission_id] = bool(accepted)
        if not accepted:
            return False
        self.store.set_setting("chatgpt_web_auto_send", "1")
        consent_var = getattr(self, "chatgpt_web_auto_send_var", None)
        if consent_var is not None:
            consent_var.set(True)
        status = getattr(self, "chatgpt_web_consent_status", None)
        if status is not None:
            status.configure(
                text="اجرای خودکار فعال است؛ مأموریت‌های داخلی پس از آماده‌سازی به ChatGPT ارسال می‌شوند."
            )
        return True

    def _dispatch_mission(self, mission_id: str) -> bool:
        """Prepare a supported channel mission for the selected free web AI."""
        if mission_id in getattr(self, "_chatgpt_web_running", set()):
            self.mission_status.configure(text="این مأموریت هم‌اکنون در ChatGPT در حال اجراست.")
            return True
        mission = self.missions.get(mission_id)
        if not mission or mission["scope"] not in SUPPORTED_MISSION_SCOPES:
            messagebox.showwarning(
                "خارج از دامنه ویترین",
                "فقط مأموریت‌های مرتبط با محتوای کانال در این نسخه به سرویس هوش مصنوعی فرستاده می‌شوند.",
                parent=self.root,
            )
            return False
        try:
            prompt = self.web_handoff.prepare(mission_id, self.ai_provider_id)
        except Exception as exc:
            messagebox.showerror("آماده‌سازی هوش مصنوعی ناموفق بود", str(exc), parent=self.root)
            return False
        if self.mission_tree.exists(mission_id):
            self.mission_tree.selection_set(mission_id)
            self.mission_tree.focus(mission_id)
            self.show_mission_detail()
        auto_submission_attempted = False
        if self.ai_provider_id == DEFAULT_AI_PROVIDER:
            has_attempt = getattr(self.missions, "has_event", None)
            try:
                auto_submission_attempted = bool(
                    has_attempt(mission_id, "mission.chatgpt_web_submission_attempted")
                ) if callable(has_attempt) else False
            except MissionError as exc:
                messagebox.showerror("بررسی سابقه ارسال ناموفق بود", str(exc), parent=self.root)
                return False
            if (
                not auto_submission_attempted
                and self._confirm_chatgpt_web_auto_send_for_first_run(mission_id)
            ):
                claim_attempt = getattr(self.missions, "claim_event", None)
                if callable(claim_attempt):
                    try:
                        claimed = claim_attempt(
                            mission_id,
                            "mission.chatgpt_web_submission_attempted",
                            "Automatic visible ChatGPT submission attempt reserved before browser interaction.",
                        )
                    except MissionError as exc:
                        messagebox.showerror(
                            "ثبت ایمن تلاش ارسال ناموفق بود",
                            f"{exc}\nهیچ متنی به ChatGPT ارسال نشد.",
                            parent=self.root,
                        )
                        return False
                    if not claimed:
                        auto_submission_attempted = True
                    else:
                        self._start_chatgpt_web_execution(mission_id, prompt)
                        return True
                else:
                    record_attempt = getattr(self.missions, "record_event", None)
                    if callable(record_attempt):
                        try:
                            record_attempt(
                                mission_id,
                                "mission.chatgpt_web_submission_attempted",
                                "Automatic visible ChatGPT submission attempt reserved before browser interaction.",
                            )
                        except MissionError as exc:
                            messagebox.showerror(
                                "ثبت ایمن تلاش ارسال ناموفق بود",
                                f"{exc}\nهیچ متنی به ChatGPT ارسال نشد.",
                                parent=self.root,
                            )
                            return False
                    self._start_chatgpt_web_execution(mission_id, prompt)
                    return True
        if not self.open_browser(AI_WEB_PROVIDERS[self.ai_provider_id]["url"]):
            return False
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(prompt)
        except tk.TclError as exc:
            messagebox.showerror(
                "کپی پرامپت ناموفق بود",
                f"صفحه باز شد، اما متن در حافظه موقت کپی نشد: {exc}",
                parent=self.root,
            )
            return False
        duplicate_warning = (
            "یک تلاش خودکار قبلی برای همین مأموریت ثبت شده است. پیش از هر ارسال تازه، در گفت‌وگوی باز بررسی کن "
            "آیا همین پرامپت قبلاً ثبت شده است؛ اگر ثبت شده، آن را دوباره نفرست و پاسخ موجود را ثبت کن.\n\n"
            if auto_submission_attempted else ""
        )
        messagebox.showinfo(
            "پرامپت آماده است",
            f"پرامپت مأموریت برای {AI_WEB_PROVIDERS[self.ai_provider_id]['label']} در حافظه موقت کپی شد و صفحه در نمایه ثابت Firefox باز شد.\n\n"
            + duplicate_warning
            + "۱) در سایت بازشده Ctrl+V را بزن و فقط اگر پیام قبلاً ثبت نشده، آن را ارسال کن.\n"
            "۲) پس از دریافت پاسخ کامل، پاسخ را کپی کن.\n"
            "۳) به ویترین برگرد و «ثبت پاسخ هوش مصنوعی» را بزن.\n\n"
            "در حالت دستی هیچ ارسالی بدون اقدام خودت انجام نمی‌شود.",
            parent=self.root,
        )
        return True

    def import_web_ai_response(self):
        selected = self.mission_tree.selection()
        if not selected:
            messagebox.showinfo("انتخاب مأموریت", "مأموریت منتظر پاسخ را انتخاب کن.", parent=self.root)
            return
        mission_id = selected[0]
        mission = self.missions.get(mission_id)
        if not mission or mission["status"] != "waiting_for_web_response":
            messagebox.showwarning("وضعیت مأموریت", "این مأموریت در انتظار پاسخ سرویس هوش مصنوعی وب نیست.", parent=self.root)
            return
        window = tk.Toplevel(self.root)
        window.title("ثبت پاسخ هوش مصنوعی وب")
        window.geometry("900x700")
        window.minsize(700, 500)
        window.configure(bg=BG)
        window.transient(self.root)
        ttk.Label(window, text="پاسخ کامل سرویس هوش مصنوعی را وارد کن", style="Title.TLabel").pack(
            anchor="e", padx=18, pady=(16, 8)
        )
        ttk.Label(
            window,
            text="پاسخ را در Firefox کپی کن؛ ویترین آن را از حافظه موقت وارد می‌کند. اگر خودکار وارد نشد، دستی جای‌گذاری کن. خروجی به‌صورت فایل Markdown نسخه‌بندی و هش‌گذاری می‌شود.",
            style="Muted.TLabel", wraplength=850, justify="right",
        ).pack(anchor="e", padx=18, pady=(0, 10))
        response = tk.Text(
            window, wrap="word", bg=PANEL, fg=TEXT, insertbackground=TEXT,
            selectbackground="#BFDBFE", relief="solid", bd=1, padx=12, pady=10,
            font=("Segoe UI", 10),
        )
        response.pack(fill="both", expand=True, padx=18, pady=8)
        try:
            # Import only content the owner explicitly copied from the visible browser.
            response.insert("1.0", self.root.clipboard_get())
        except tk.TclError:
            pass
        def save_response():
            value = response.get("1.0", "end").strip()
            try:
                result = self.web_handoff.deliver(mission_id, value)
            except (WebAIHandoffError, MissionError, OSError) as exc:
                messagebox.showerror("ثبت تحویل ناموفق بود", str(exc), parent=window)
                return
            draft_note = ""
            try:
                draft_id = self._save_delivery_to_content_library(mission_id, result)
                draft_note = f"\n\nشناسه پیش‌نویس کتابخانه محتوا: {draft_id}"
            except (OperationsError, OSError, KeyError, ValueError) as exc:
                draft_note = f"\n\nذخیره در کتابخانه محتوا انجام نشد: {exc}"
            if result.get("review_method") == "same-model-self-review":
                draft_note += (
                    "\n\nروش بازبینی: خودبازبینی همان مدل وب؛ این بررسی مستقل نیست "
                    "و بازبینی مالک همچنان الزامی است."
                )
            window.destroy()
            self.refresh_missions()
            self.refresh()
            self.mission_status.configure(
                text=(
                    "پاسخ سرویس وب ثبت شد؛ خودبازبینی همان مدل انجام شده، "
                    "اما راستی‌آزمایی مستقل نیست و بازبینی مالک لازم است."
                    if result.get("review_method") == "same-model-self-review"
                    else "پاسخ سرویس وب ثبت شد؛ خروجی به‌صورت پیش‌نویس داخلی ذخیره شد."
                )
            )
            messagebox.showinfo(
                "خروجی ثبت شد",
                f"فایل تحویل ذخیره شد:\n{result['artifact_path']}\n\nSHA-256: {result['artifact_sha256']}"
                + draft_note,
                parent=self.root,
            )
            next_mission = next(
                (item for item in reversed(self.missions.list_runs())
                 if item["scope"] in SUPPORTED_MISSION_SCOPES
                 and item["status"] == "waiting_for_executor"),
                None,
            )
            if next_mission:
                self._dispatch_mission(next_mission["id"])
        ttk.Button(window, text="ثبت و تحویل خروجی", command=save_response,
                   style="Accent.TButton").pack(anchor="e", padx=18, pady=(6, 18))

    def open_public_channel_overview(self, *, auto_start: bool = False):
        profile = self.operations.get_channel_profile()
        username = profile.get("public_channel_username", "")
        if not username:
            if auto_start:
                self.home_channel_connection_status.configure(
                    text="شناسه عمومی ثبت نشده؛ چرخه محتوا با مشخصات کانال و تحقیق عمومی شروع می‌شود."
                )
                self._create_channel_topic_mission_from_snapshot(None)
            else:
                messagebox.showinfo(
                    "شناسه کانال لازم است",
                    "اگر کانال عمومی است، شناسه آن را یک‌بار در «مشخصات کانال» ثبت کن. "
                    "برای کانال خصوصی، این مسیر عمومی قابل استفاده نیست.",
                    parent=self.root,
                )
            return
        if self._public_channel_read_running:
            self.home_channel_connection_status.configure(
                text="دریافت صفحه عمومی کانال در حال انجام است؛ درخواست تکراری نادیده گرفته شد."
            )
            return
        self._public_channel_read_running = True
        self._sync_mission_activity()
        self.home_channel_connection_status.configure(
            text=f"در حال دریافت صفحه عمومی @{username} از دامنه رسمی ایتا…"
        )

        def worker():
            try:
                snapshot = PublicEitaaChannelReader().fetch(username)
                error = None
            except Exception as exc:
                snapshot = None
                error = str(exc)

            def finish():
                self._public_channel_read_running = False
                self._sync_mission_activity()
                if error:
                    self.home_channel_connection_status.configure(
                        text=f"دریافت کانال عمومی ناموفق بود: {error}"
                    )
                    messagebox.showwarning(
                        "خواندن کانال عمومی انجام نشد",
                        error + ("\nچرخه محتوا با مشخصات کانال و تحقیق عمومی ادامه می‌یابد." if auto_start else ""),
                        parent=self.root,
                    )
                    if auto_start:
                        self._create_channel_topic_mission_from_snapshot(None)
                    return
                self.home_channel_connection_status.configure(
                    text=f"صفحه عمومی @{snapshot.username} خوانده شد؛ "
                         f"{len(snapshot.posts)} پست قابل مشاهده دریافت شد. این اتصال فقط خواندنی است."
                )
                if auto_start:
                    # The one-click Start flow should continue directly into
                    # analysis; do not flash an intermediate snapshot window.
                    self._create_channel_topic_mission_from_snapshot(snapshot)
                else:
                    self._show_public_channel_snapshot(snapshot)

            try:
                self.root.after(0, finish)
            except tk.TclError:
                self._public_channel_read_running = False
                self._sync_mission_activity()

        try:
            threading.Thread(
                target=worker, name="Vitrin-Public-Channel-Read", daemon=True
            ).start()
        except RuntimeError as exc:
            self._public_channel_read_running = False
            self._sync_mission_activity()
            self.home_channel_connection_status.configure(
                text=f"شروع دریافت کانال عمومی ناموفق بود: {exc}"
            )
            if auto_start:
                self._create_channel_topic_mission_from_snapshot(None)
            else:
                messagebox.showwarning(
                    "شروع دریافت کانال ناموفق بود", str(exc), parent=self.root
                )

    def start_content_cycle(self):
        if self._public_channel_read_running:
            self.mission_status.configure(
                text="دریافت صفحه عمومی کانال در حال انجام است؛ چرخه تکراری شروع نشد."
            )
            return
        active = next(
            (
                item for item in self.missions.list_runs()
                if item["scope"] in SUPPORTED_MISSION_SCOPES
                and (
                    item["status"] not in {"completed", "failed", "cancelled"}
                    or item["id"] in self._api_mission_running
                    or item["id"] in self._research_running
                )
            ),
            None,
        )
        if active:
            self.refresh_missions()
            if self.mission_tree.exists(active["id"]):
                self.mission_tree.selection_set(active["id"])
                self.mission_tree.focus(active["id"])
                self.show_mission_detail()
            self.mission_status.configure(
                text="یک مأموریت محتوایی ناتمام پیدا شد؛ همان مأموریت انتخاب شد و چرخه تازه‌ای ساخته نشد."
            )
            if active["status"] == "waiting_for_executor":
                if self.groq_ai.is_ready():
                    self.execute_selected_mission_with_groq(active["id"])
                else:
                    self._collect_public_research_before_approval(active["id"], for_groq=False)
            elif active["status"] == "waiting_for_web_response":
                if self._chatgpt_web_auto_send_enabled():
                    self._dispatch_mission(active["id"])
                else:
                    # Manual mode still needs a concrete next step: open ChatGPT
                    # and copy the prepared prompt through the existing dispatcher.
                    self._dispatch_mission(active["id"])
            return
        profile = self.operations.get_channel_profile()
        username = profile.get("public_channel_username", "")
        if username:
            self.open_public_channel_overview(auto_start=True)
        else:
            self.home_channel_connection_status.configure(
                text="شناسه عمومی ثبت نشده؛ چرخه محتوا بر اساس مشخصات کانال و تحقیق عمومی شروع می‌شود."
            )
            self._create_channel_topic_mission_from_snapshot(None)

    def _create_channel_topic_mission_from_snapshot(self, snapshot=None):
        active = next(
            (
                item for item in self.missions.list_runs()
                if item["scope"] in SUPPORTED_MISSION_SCOPES
                and (
                    item["status"] not in {"completed", "failed", "cancelled"}
                    or item["id"] in self._api_mission_running
                    or item["id"] in self._research_running
                )
            ),
            None,
        )
        if active:
            self.mission_status.configure(
                text="یک مأموریت محتوایی ناتمام وجود دارد؛ برای جلوگیری از هم‌پوشانی، مأموریت تازه ساخته نشد."
            )
            return active["id"]

        channel_profile = self.operations.get_channel_profile()
        posts = snapshot.posts if snapshot else ()
        brief = build_channel_performance_brief(
            self.operations.channel_profile_brief(),
            posts,
            channel_profile=channel_profile,
            pages_read=snapshot.pages_read if snapshot else 0,
            more_available=snapshot.more_available if snapshot else False,
        )
        try:
            mission_id = self.missions.create(
                scope="channel_management",
                title="تحلیل عملکرد و انتخاب موضوعات بعدی",
                brief=brief,
            )
        except (MissionError, OSError, ValueError) as exc:
            messagebox.showerror("چرخه محتوا شروع نشد", str(exc), parent=self.root)
            return None
        for label, value in self._scope_by_label.items():
            if value == "channel_management":
                self.scope_choice.set(label)
                break
        self.refresh_missions()
        self.refresh()
        if self.mission_tree.exists(mission_id):
            self.mission_tree.selection_set(mission_id)
            self.mission_tree.focus(mission_id)
            self.show_mission_detail()
        self.mission_status.configure(
            text="چرخه کامل محتوا شروع شد: تحلیل داده‌های عمومی، تحقیق موضوعی، اولویت‌بندی، انتخاب موضوع و ساخت پیش‌نویس."
        )
        if self.groq_ai.is_ready():
            self.execute_selected_mission_with_groq(mission_id)
        else:
            self._collect_public_research_before_approval(mission_id, for_groq=False)
        return mission_id

    def _show_public_channel_snapshot(self, snapshot, *, auto_start: bool = False):
        window = tk.Toplevel(self.root)
        window.title(f"پست‌های عمومی ایتا — @{snapshot.username}")
        window.geometry("1080x700")
        window.minsize(860, 560)
        window.configure(bg=BG)
        window.transient(self.root)
        total_views = sum(post.views or 0 for post in snapshot.posts)
        known_views = sum(post.views is not None for post in snapshot.posts)
        ttk.Label(
            window, text=f"کانال عمومی @{snapshot.username}",
            style="Title.TLabel",
        ).pack(anchor="e", padx=18, pady=(16, 4))
        ttk.Label(
            window,
            text=f"تعداد پست‌های دریافت‌شده: {len(snapshot.posts)}    |    "
                 f"صفحات بررسی‌شده: {snapshot.pages_read}    |    "
                 f"مجموع بازدیدهای قابل خواندن: {total_views:,}    |    "
                 f"پست دارای آمار بازدید: {known_views}    |    "
                 f"زمان دریافت: {snapshot.fetched_at}",
            style="Muted.TLabel", justify="right",
        ).pack(anchor="e", padx=18, pady=(0, 8))
        ttk.Label(
            window,
            text=("این داده‌ها فقط از صفحه عمومی ایتا خوانده شده‌اند؛ این مسیر وارد حساب نمی‌شود، "
                  "پیام خصوصی نمی‌خواند و هیچ تغییری در کانال ایجاد نمی‌کند. "
                  + ("به سقف صفحات این بررسی رسیدیم؛ ممکن است پست‌های قدیمی‌تر وجود داشته باشند."
                     if snapshot.more_available else "صفحات قابل دریافت این بررسی تمام شدند.")),
            style="Muted.TLabel", justify="right", wraplength=1020,
        ).pack(anchor="e", padx=18, pady=(0, 8))
        analytics = summarize_public_channel(snapshot.posts)
        average_label = (
            f"{analytics.average_views:,.1f}" if analytics.average_views is not None else "داده کافی نیست"
        )
        median_label = (
            f"{analytics.median_views:,.1f}" if analytics.median_views is not None else "داده کافی نیست"
        )
        ttk.Label(
            window,
            text=(f"میانگین بازدید پست‌های دارای آمار: {average_label}  |  "
                  f"میانه بازدید: {median_label}  |  "
                  f"پست دارای تصویر: {analytics.photo_posts}  |  "
                  f"بدون آمار بازدید: {analytics.unknown_views}"),
            style="Muted.TLabel", justify="right",
        ).pack(anchor="e", padx=18, pady=(0, 4))
        top_text = "  |  ".join(
            f"#{post.post_id}: {post.views:,} بازدید"
            for post in analytics.top_posts[:3]
        ) or "هنوز آمار بازدید قابل مقایسه‌ای ثبت نشده است"
        ttk.Label(
            window, text=f"پربازدیدترین پست‌های این نمونه: {top_text}",
            style="Muted.TLabel", justify="right", wraplength=1020,
        ).pack(anchor="e", padx=18, pady=(0, 12))
        channel_profile = self.operations.get_channel_profile()
        topic_analysis = analyze_channel_topics(
            snapshot.posts, channel_profile.get("content_pillars", "")
        )
        topic_summary = "  |  ".join(
            f"{topic.pillar}: میانگین {topic.average_views:,.0f} بازدید در {topic.known_views} پست"
            for topic in topic_analysis.topics
            if topic.average_views is not None
        ) or "برای ستون‌های محتوایی داده بازدید کافی نیست"
        uncovered = "، ".join(topic_analysis.uncovered_pillars) or "—"
        ttk.Label(
            window,
            text=f"عملکرد موضوعی (تطبیق واژگانی با ستون‌های کانال): {topic_summary}    |    ستون‌های بدون تطبیق در نمونه: {uncovered}",
            style="Muted.TLabel", justify="right", wraplength=1020,
        ).pack(anchor="e", padx=18, pady=(0, 8))
        split = ttk.Frame(window)
        split.pack(fill="both", expand=True, padx=16, pady=8)
        tree = ttk.Treeview(
            split, columns=("date", "views", "media"), show="tree headings", height=18
        )
        tree.heading("#0", text="پست")
        tree.heading("date", text="تاریخ")
        tree.heading("views", text="بازدید")
        tree.heading("media", text="رسانه")
        tree.column("#0", width=560, anchor="e")
        tree.column("date", width=190, anchor="center")
        tree.column("views", width=110, anchor="center")
        tree.column("media", width=90, anchor="center")
        tree.pack(side="top", fill="both", expand=True)
        detail = tk.Text(
            split, height=8, wrap="word", bg=PANEL, fg=TEXT,
            relief="solid", bd=1, padx=12, pady=10, font=("Segoe UI", 10),
            state="disabled",
        )
        detail.pack(fill="x", pady=(10, 0))
        by_id = {}
        for post in snapshot.posts:
            iid = str(post.post_id)
            by_id[iid] = post
            first_line = next((line.strip() for line in post.text.splitlines() if line.strip()), "")
            tree.insert(
                "", "end", iid=iid,
                text=f"#{post.post_id}  {first_line[:100] or 'بدون متن'}",
                values=(
                    post.published_at[:16] if post.published_at else "—",
                    f"{post.views:,}" if post.views is not None else "—",
                    "دارد" if post.photos else "ندارد",
                ),
            )
        def show_post(_event=None):
            selected = tree.selection()
            if not selected:
                return
            post = by_id[selected[0]]
            detail.configure(state="normal")
            detail.delete("1.0", "end")
            detail.insert("1.0", post.text)
            detail.configure(state="disabled")
        tree.bind("<<TreeviewSelect>>", show_post)
        children = tree.get_children()
        if children:
            tree.selection_set(children[0])
            show_post()

        def create_inspired_content():
            selected = tree.selection()
            if not selected:
                messagebox.showinfo(
                    "انتخاب پست", "ابتدا یک پست عمومی را انتخاب کن.", parent=window
                )
                return
            post = by_id[selected[0]]
            active = next(
                (
                    item for item in self.missions.list_runs()
                    if item["scope"] in SUPPORTED_MISSION_SCOPES
                    and (
                        item["status"] not in {"completed", "failed", "cancelled"}
                        or item["id"] in self._api_mission_running
                        or item["id"] in self._research_running
                    )
                ),
                None,
            )
            if active:
                messagebox.showwarning(
                    "مأموریت فعال وجود دارد",
                    "یک مأموریت تولید محتوا هنوز ناتمام است. ابتدا همان را تکمیل کن تا کارها با هم تداخل نکنند.",
                    parent=window,
                )
                return
            try:
                brief = build_public_post_inspiration_brief(
                    self.operations.channel_profile_brief(), post
                )
            except PublicChannelError as exc:
                messagebox.showerror("ساخت شرح محتوا ناموفق بود", str(exc), parent=window)
                return
            try:
                mission_id = self.missions.create(
                    scope="channel_content",
                    title=f"ایده محتوایی از پست عمومی #{post.post_id}",
                    brief=brief,
                )
            except (MissionError, OSError) as exc:
                messagebox.showerror("شروع تولید محتوا ناموفق بود", str(exc), parent=window)
                return
            for label, value in self._scope_by_label.items():
                if value == "channel_content":
                    self.scope_choice.set(label)
                    break
            self.refresh_missions()
            self.refresh()
            if self.mission_tree.exists(mission_id):
                self.mission_tree.selection_set(mission_id)
                self.mission_tree.focus(mission_id)
                self.show_mission_detail()
            window.destroy()
            self.mission_status.configure(
                text=f"مأموریت تولید محتوای تازه از پست عمومی #{post.post_id} ساخته شد."
            )
            if self.groq_ai.is_ready():
                self.execute_selected_mission_with_groq(mission_id)
            else:
                self._dispatch_mission(mission_id)

        def create_performance_topic_mission():
            window.destroy()
            self._create_channel_topic_mission_from_snapshot(snapshot)

        actions = ttk.Frame(window)
        actions.pack(fill="x", padx=18, pady=(0, 14))
        ttk.Button(
            actions, text="تحلیل عملکرد و انتخاب موضوعات بعدی",
            command=create_performance_topic_mission, style="Accent.TButton",
        ).pack(side="right", padx=4)
        ttk.Button(
            actions, text="ایده‌گیری و تولید محتوای تازه از پست انتخاب‌شده",
            command=create_inspired_content,
        ).pack(side="right", padx=4)
        if auto_start:
            window.after(250, create_performance_topic_mission)

    def open_channel_profile(self):
        window = tk.Toplevel(self.root)
        window.title("مشخصات ثابت کانال")
        window.geometry("820x760")
        window.minsize(680, 600)
        window.configure(bg=BG)
        window.transient(self.root)
        ttk.Label(window, text="هویت و راهنمای محتوای کانال", style="Title.TLabel").pack(
            anchor="e", padx=18, pady=(16, 5)
        )
        ttk.Label(
            window,
            text="این اطلاعات یک‌بار ذخیره می‌شوند و به مأموریت‌های محتوایی جدید داده می‌شوند تا ایده‌ها، متن‌ها و برنامه‌ها با مخاطب و لحن کانال هماهنگ باشند. هر بخش اختیاری است؛ اطلاعات حساس یا اطلاعات خصوصی کاربران را وارد نکن.",
            style="Muted.TLabel", justify="right", wraplength=770,
        ).pack(anchor="e", padx=18, pady=(0, 12))
        profile = self.operations.get_channel_profile()
        fields = [
            ("channel_name", "نام و موضوع کانال", 2),
            ("channel_description", "معرفی فعلی کانال (متن درباره/بیو)", 4),
            ("public_channel_username", "شناسه عمومی کانال در ایتا (اختیاری)", 2),
            ("audience", "مخاطبان هدف و نیازهای آن‌ها", 4),
            ("brand_voice", "لحن و شخصیت برند؛ چه‌طور بنویسیم؟", 4),
            ("content_pillars", "ستون‌ها و موضوعات اصلی محتوا", 4),
            ("forbidden_topics", "موضوعات، ادعاها و عبارت‌های ممنوع", 3),
            ("default_cta", "فراخوان اقدام پیش‌فرض", 2),
            ("format_preferences", "قالب‌ها، طول و ترجیحات انتشار", 3),
        ]
        editors = {}
        container = ttk.Frame(window)
        container.pack(fill="both", expand=True, padx=18, pady=6)
        canvas = tk.Canvas(
            container, bg=BG, highlightthickness=0, borderwidth=0,
        )
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        body = ttk.Frame(canvas)
        body_window = canvas.create_window((0, 0), window=body, anchor="nw")

        def update_scroll_region(_event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def resize_profile_body(event):
            canvas.itemconfigure(body_window, width=event.width)

        body.bind("<Configure>", update_scroll_region)
        canvas.bind("<Configure>", resize_profile_body)
        for key, label, height in fields:
            panel = ttk.Frame(body)
            panel.pack(fill="x", pady=4)
            ttk.Label(panel, text=label, style="Section.TLabel").pack(anchor="e")
            editor = tk.Text(
                panel, height=height, wrap="word", bg=PANEL, fg=TEXT,
                insertbackground=TEXT, selectbackground="#BFDBFE",
                relief="solid", bd=1, padx=8, pady=6, font=("Segoe UI", 9),
            )
            editor.pack(fill="x", pady=(3, 0))
            editor.insert("1.0", profile.get(key, ""))
            editors[key] = editor

        def save():
            values = {
                key: (
                    editor.get("1.0", "end-1c")
                    if key == "public_channel_username"
                    else editor.get("1.0", "end-1c").strip()
                )
                for key, editor in editors.items()
            }
            try:
                self.operations.save_channel_profile(values)
            except OperationsError as exc:
                messagebox.showerror("ذخیره مشخصات کانال", str(exc), parent=window)
                return
            window.destroy()
            self.mission_status.configure(
                text="مشخصات کانال ذخیره شد؛ مأموریت‌های جدید از این راهنمای ثابت استفاده می‌کنند."
            )
            messagebox.showinfo(
                "ذخیره شد",
                "راهنمای کانال برای مأموریت‌های جدید ذخیره شد. مأموریت‌های در حال انتظار با مشخصات قبلی باقی می‌مانند.",
                parent=self.root,
            )

        controls = ttk.Frame(window)
        controls.pack(fill="x", padx=18, pady=14)
        ttk.Button(controls, text="ذخیره مشخصات کانال", command=save,
                   style="Accent.TButton").pack(side="right")
        ttk.Button(controls, text="انصراف", command=window.destroy).pack(side="right", padx=6)

    def _save_delivery_to_content_library(self, mission_id: str, result: dict) -> str:
        """Import only a hash-verified structured channel post into the local draft library."""
        artifact_path = Path(result["artifact_path"])
        payload = artifact_path.read_bytes()
        actual_hash = hashlib.sha256(payload).hexdigest()
        if not result.get("artifact_sha256") or actual_hash != result["artifact_sha256"]:
            raise OperationsError("تمامیت فایل تحویل تأیید نشد؛ پیش‌نویس محتوا ساخته نشد.")
        try:
            delivery_text = payload.decode("utf-8")
        except UnicodeError as exc:
            raise OperationsError("فایل تحویل متن UTF-8 معتبر نیست.") from exc

        mission = self.missions.get(mission_id)
        if not mission or mission["scope"] not in {"channel_management", "channel_content"}:
            raise OperationsError(
                "فقط پیش‌نویس ساختاریافته مأموریت تولید/مدیریت محتوای کانال به کتابخانه انتشار وارد می‌شود."
            )

        draft_source = delivery_text
        stage_results = result.get("stages")
        try:
            research_sources = self.missions.list_research_sources(mission_id)
            research_pages = self.missions.list_research_pages(mission_id)
        except Exception as exc:
            raise OperationsError(
                "خواندن شواهد تحقیق ثبت‌شده ناموفق بود؛ پیش‌نویس بدون امکان ردیابی منابع وارد کتابخانه نمی‌شود."
            ) from exc
        supported_s02_urls: set[str] | None = None
        if stage_results is not None:
            expected_stage_count = result.get("stage_count")
            plan = mission.get("plan") or []
            if (
                not isinstance(stage_results, list)
                or not stage_results
                or type(expected_stage_count) is not int
                or expected_stage_count != len(stage_results)
                or expected_stage_count != len(plan)
                or any(
                    not isinstance(stage, dict)
                    or stage.get("stage") != index + 1
                    or stage.get("title") != plan[index]
                    for index, stage in enumerate(stage_results)
                )
            ):
                raise OperationsError(
                    "فهرست کامل مراحل مأموریت موجود نیست؛ ورود پیش‌نویس به کتابخانه مسدود شد."
                )
            final_stage = stage_results[-1]
            if (
                not isinstance(final_stage, dict)
                or final_stage.get("stage") != expected_stage_count
                or final_stage.get("title") != plan[-1]
                or not isinstance(final_stage.get("quality_gate"), dict)
                or final_stage["quality_gate"].get("status") not in {"passed", "review_required"}
            ):
                raise OperationsError("مرحله نهایی تولید محتوا یا کنترل ایستای آن معتبر نیست.")
            try:
                stage_path = Path(final_stage["artifact_path"])
                stage_payload = stage_path.read_bytes()
            except (KeyError, TypeError, OSError) as exc:
                raise OperationsError("خروجی مرحله نهایی برای استخراج پیش‌نویس پیدا نشد.") from exc
            stage_digest = hashlib.sha256(stage_payload).hexdigest()
            expected_digest = final_stage.get("artifact_sha256")
            if (
                not isinstance(expected_digest, str)
                or len(expected_digest) != 64
                or any(char not in "0123456789abcdef" for char in expected_digest)
                or stage_digest != expected_digest
            ):
                raise OperationsError("تمامیت خروجی مرحله نهایی تأیید نشد؛ پیش‌نویس وارد کتابخانه نشد.")
            try:
                draft_source = stage_payload.decode("utf-8")
            except UnicodeError as exc:
                raise OperationsError("خروجی مرحله نهایی متن UTF-8 معتبر نیست.") from exc
            supported_s02_urls = _supported_s02_claim_urls(stage_results)
            _validate_final_draft_review_metadata(stage_results, research_pages)

        try:
            selected = extract_selected_topic_draft(draft_source)
        except ValueError as exc:
            raise OperationsError(str(exc)) from exc

        sources = [f"mission://{mission_id}"]
        for line in mission.get("brief", "").splitlines():
            if line.startswith("منبع عمومی ایتا:"):
                source_url = line.split(":", 1)[1].strip()
                if source_url.startswith("https://eitaa.com/"):
                    sources.append(source_url)

        if supported_s02_urls is None:
            # Manual web prompts include only the six newest search leads and two
            # newest captured pages; revalidate against that exact bounded evidence set.
            manual_sources = sorted(
                research_sources,
                key=lambda item: (str(item.get("collected_at", "")), str(item.get("url", ""))),
                reverse=True,
            )[:6]
            manual_pages = sorted(
                research_pages,
                key=lambda item: (str(item.get("collected_at", "")), str(item.get("url", ""))),
                reverse=True,
            )[:2]
            sources.extend(item["url"] for item in manual_sources)
            sources.extend(item["url"] for item in manual_pages)
            known_sources = set(sources)
            unverified_sources = [
                url for url in selected["source_urls"] if url not in known_sources
            ]
            if unverified_sources:
                raise OperationsError(
                    "پیش‌نویس به منبعی ارجاع داده که در شواهد ثبت‌شده این مأموریت وجود ندارد؛ "
                    "لینک تأییدنشده به کتابخانه وارد نشد."
                )
        else:
            normalized_selected = {
                normalize_source_url(url) for url in selected["source_urls"]
            }
            if "" in normalized_selected or not normalized_selected.issubset(supported_s02_urls):
                raise OperationsError(
                    "پیش‌نویس به منبعی ارجاع داده که ادعای factual آن از بازبینی مدل دوم عبور نکرده است؛ "
                    "لینک سرنخ یا منبع تأییدنشده وارد کتابخانه نشد."
                )
            sources.extend(sorted(normalized_selected))

        body = selected["body"]
        extras = []
        if selected["cta"] and selected["cta"] not in body:
            extras.append(selected["cta"])
        missing_tags = [tag for tag in selected["hashtags"] if tag not in body]
        if missing_tags:
            extras.append(" ".join(missing_tags))
        if extras:
            body = body.rstrip() + "\n\n" + "\n".join(extras)
        if len(body) > 4000:
            raise OperationsError("پیش‌نویس موضوع منتخب پس از افزودن CTA و هشتگ‌ها بیش از ۴۰۰۰ نویسه شد.")

        if supported_s02_urls is None:
            if result.get("review_method") != "same-model-self-review":
                raise OperationsError(
                    "روش خودبازبینی پاسخ وب ثبت نشده است؛ پیش‌نویس وارد کتابخانه نشد."
                )
            try:
                ledger_block = extract_tagged_block(draft_source, "claim_evidence")
                research_review_block = extract_tagged_block(draft_source, "research_review")
                final_review_block = extract_tagged_block(draft_source, "final_draft_review")
            except ValueError as exc:
                raise OperationsError(
                    "دفتر شواهد یا بلوک بازبینی در فایل تحویل کامل نیست؛ "
                    "پیش‌نویس وارد کتابخانه نشد. "
                    f"جزئیات: {exc}"
                ) from exc
            claim_evidence = validate_claim_evidence(
                ledger_block, manual_sources, manual_pages
            )
            if claim_evidence["status"] == "blocked":
                raise OperationsError(
                    "دفتر شواهد پاسخ وب از کنترل منبع و نقل‌قول عبور نکرد؛ "
                    "پیش‌نویس وارد کتابخانه نشد."
                )
            research_review = validate_semantic_review(
                research_review_block,
                ledger_block,
                page_records=manual_pages,
                review_method="same-model-self-review",
            )
            if research_review["status"] == "blocked":
                raise OperationsError(
                    "خودبازبینی ادعاهای تحقیق پاسخ وب معتبر نیست؛ پیش‌نویس وارد کتابخانه نشد."
                )
            final_review = validate_final_draft_review(
                final_review_block,
                body,
                ledger_block,
                page_records=manual_pages,
                source_urls=selected["source_urls"],
                media_brief=selected["visual_brief"],
                review_method="same-model-self-review",
            )
            if final_review["status"] == "blocked":
                raise OperationsError(
                    "خودبازبینی ادعاهای متن نهایی یا بریف رسانه معتبر نیست؛ "
                    "پیش‌نویس وارد کتابخانه نشد."
                )
            if (
                result.get("claim_evidence_status") != claim_evidence["status"]
                or result.get("research_review_status") != research_review["status"]
                or result.get("final_draft_review_status") != final_review["status"]
            ):
                raise OperationsError(
                    "وضعیت بازبینی ثبت‌شده با محتوای فایل تحویل سازگار نیست؛ پیش‌نویس وارد کتابخانه نشد."
                )

        return self.operations.create_content_draft(
            title=selected["title"],
            body=body,
            channel="eitaa",
            sources=list(dict.fromkeys(sources)),
            visual_brief=selected["visual_brief"],
            claim_reviewed=True,
        )

    def open_content_library(self):
        window = tk.Toplevel(self.root)
        window.title("کتابخانه محتوای کانال")
        window.geometry("1120x760")
        window.minsize(900, 620)
        window.configure(bg=BG)
        window.transient(self.root)
        ttk.Label(window, text="کتابخانه پیش‌نویس‌های کانال", style="Title.TLabel").pack(
            anchor="e", padx=18, pady=(16, 4)
        )
        ttk.Label(
            window,
            text="خروجی مأموریت‌ها پس از بررسی هش فایل به‌صورت پیش‌نویس محلی ذخیره می‌شود. ویرایش، تاریخچه نسخه و چک‌لیست QA ثبت می‌شود. پیش‌نویس‌های AI پس از کنترل خودکار شواهد برای بازبینی مالک آماده می‌شوند؛ پیش‌نویس‌های دستی همچنان به QA نیاز دارند. انتشار فوری فقط پس از بررسی اتصال، تأیید کانال در پنل ایتایار و تأیید نهایی مالک فعال است؛ زمان‌بندی خودکار غیرفعال است.",
            style="Muted.TLabel", justify="right", wraplength=1060,
        ).pack(anchor="e", padx=18, pady=(0, 12))
        body = ttk.Frame(window)
        body.pack(fill="both", expand=True, padx=16, pady=8)
        left = ttk.Frame(body)
        left.pack(side="left", fill="y", padx=(0, 12))
        right = ttk.Frame(body)
        right.pack(side="right", fill="both", expand=True)
        tree = ttk.Treeview(left, columns=("qa", "updated"), show="tree headings", height=20)
        tree.heading("#0", text="عنوان محتوا")
        tree.heading("qa", text="QA")
        tree.heading("updated", text="آخرین تغییر")
        tree.column("#0", width=235, anchor="e")
        tree.column("qa", width=90, anchor="center")
        tree.column("updated", width=130, anchor="center")
        tree.pack(fill="both", expand=True)
        ttk.Label(right, text="عنوان", style="Section.TLabel").pack(anchor="e")
        title_var = tk.StringVar()
        ttk.Entry(right, textvariable=title_var, justify="right").pack(fill="x", pady=(5, 10))
        ttk.Label(right, text="منابع (با ویرگول جدا شوند)", style="Section.TLabel").pack(anchor="e")
        sources_var = tk.StringVar()
        ttk.Entry(right, textvariable=sources_var, justify="right").pack(fill="x", pady=(5, 10))
        visual_brief_row = ttk.Frame(right)
        visual_brief_row.pack(fill="x", pady=(2, 2))
        ttk.Label(
            visual_brief_row,
            text="بریف بصری؛ راهنمای ساخت دستی تصویر/ویدئو، در پست منتشر نمی‌شود",
            style="Section.TLabel",
        ).pack(side="right")
        ttk.Button(
            visual_brief_row, text="کپی بریف",
            command=lambda: copy_visual_brief(),
        ).pack(side="left")
        visual_brief_editor = tk.Text(
            right, wrap="word", height=4, bg=PANEL, fg=TEXT,
            insertbackground=TEXT, selectbackground="#BFDBFE",
            relief="solid", bd=1, padx=10, pady=6, font=("Segoe UI", 9),
        )
        visual_brief_editor.pack(fill="x", pady=(2, 8))
        ttk.Label(right, text="متن پیش‌نویس", style="Section.TLabel").pack(anchor="e")
        editor = tk.Text(
            right, wrap="word", bg=PANEL, fg=TEXT, insertbackground=TEXT,
            selectbackground="#BFDBFE", relief="solid", bd=1, padx=12, pady=10,
            font=("Segoe UI", 10),
        )
        editor.pack(fill="both", expand=True, pady=(5, 10))
        asset_tree = ttk.Treeview(
            right, columns=("size", "hash"), show="tree headings", height=3
        )
        asset_tree.heading("#0", text="رسانه‌های پیوست‌شده")
        asset_tree.heading("size", text="حجم")
        asset_tree.heading("hash", text="SHA-256")
        asset_tree.column("#0", width=250, anchor="e")
        asset_tree.column("size", width=90, anchor="center")
        asset_tree.column("hash", width=330, anchor="w")
        asset_tree.pack(fill="x", pady=(0, 6))
        selected_id = {"value": None}
        qa_labels = CONTENT_QA_LABELS

        def refresh_tree(select_id=None):
            for item in tree.get_children():
                tree.delete(item)
            labels = {"draft": "پیش‌نویس", "needs_review": "نیازمند بازبینی",
                      "passed": "QA موفق", "blocked": "مسدود"}
            for item in self.operations.list_content_drafts():
                qa_label = labels.get(item["qa_status"], item["qa_status"])
                if item["qa_status"] == "needs_review" and item.get("claim_review_required") == 1:
                    qa_label = "آماده تأیید نهایی مالک"
                tree.insert(
                    "", "end", iid=item["id"], text=item["title"],
                    values=(qa_label, item["updated_at"][:16]),
                )
            if select_id and tree.exists(select_id):
                tree.selection_set(select_id)
                tree.focus(select_id)
                load_selected()

        def load_selected(_event=None):
            selected = tree.selection()
            if not selected:
                return
            draft = self.operations.get_content_draft(selected[0])
            if not draft:
                return
            selected_id["value"] = draft["id"]
            title_var.set(draft["title"])
            sources_var.set(", ".join(draft["sources"]))
            visual_brief_editor.delete("1.0", "end")
            visual_brief_editor.insert("1.0", draft.get("visual_brief", ""))
            editor.delete("1.0", "end")
            editor.insert("1.0", draft["body"])
            refresh_assets(draft["id"])

        def refresh_assets(content_id=None):
            for item in asset_tree.get_children():
                asset_tree.delete(item)
            if not content_id:
                return
            for asset in self.operations.list_content_assets(content_id):
                asset_tree.insert(
                    "", "end", iid=asset["id"], text=asset["name"],
                    values=(f"{asset['size_bytes']:,} بایت", asset["sha256"]),
                )

        def preview_media():
            selected = asset_tree.selection()
            if not selected or not selected_id["value"]:
                messagebox.showinfo(
                    "انتخاب رسانه", "ابتدا یک رسانه را از فهرست پیوست‌ها انتخاب کن.",
                    parent=window,
                )
                return
            try:
                asset = next(
                    (
                        item for item in self.operations.list_content_assets(selected_id["value"])
                        if item["id"] == selected[0]
                    ),
                    None,
                )
                if asset is None:
                    messagebox.showerror(
                        "رسانه پیدا نشد", "رسانه انتخاب‌شده دیگر در این پیش‌نویس وجود ندارد.",
                        parent=window,
                    )
                    refresh_assets(selected_id["value"])
                    return
                self._show_verified_media_preview(asset, window)
            except (OperationsError, OSError) as exc:
                messagebox.showerror("بازکردن رسانه", str(exc), parent=window)

        def add_media():
            if not selected_id["value"]:
                save_draft()
            if not selected_id["value"]:
                return
            selected = filedialog.askopenfilename(
                parent=window, title="انتخاب رسانه برای پست",
                filetypes=[
                    ("رسانه‌های مجاز", "*.jpg *.jpeg *.png *.webp *.gif *.mp4 *.pdf"),
                    ("همه فایل‌ها", "*.*"),
                ],
            )
            if not selected:
                return
            try:
                self.operations.add_content_asset(selected_id["value"], selected)
                refresh_assets(selected_id["value"])
                _refresh_content_tree_status(tree, self.operations, selected_id["value"])
            except (OperationsError, OSError) as exc:
                messagebox.showerror("افزودن رسانه", str(exc), parent=window)

        def remove_media():
            selected = asset_tree.selection()
            if not selected:
                messagebox.showinfo("انتخاب رسانه", "ابتدا یک رسانه را انتخاب کن.", parent=window)
                return
            if not messagebox.askyesno("حذف رسانه", "رسانه انتخاب‌شده از این پیش‌نویس حذف شود؟", parent=window):
                return
            try:
                self.operations.delete_content_asset(selected[0])
                refresh_assets(selected_id["value"])
                _refresh_content_tree_status(tree, self.operations, selected_id["value"])
            except OperationsError as exc:
                messagebox.showerror("حذف رسانه", str(exc), parent=window)

        def new_draft():
            selected_id["value"] = None
            tree.selection_remove(tree.selection())
            title_var.set("")
            sources_var.set("")
            visual_brief_editor.delete("1.0", "end")
            editor.delete("1.0", "end")
            refresh_assets(None)

        def copy_visual_brief():
            visual_brief = visual_brief_editor.get("1.0", "end").strip()
            if not visual_brief:
                messagebox.showinfo(
                    "بریف بصری", "برای این پست هنوز بریف بصری ثبت نشده است.", parent=window
                )
                return
            try:
                window.clipboard_clear()
                window.clipboard_append(visual_brief)
                window.update_idletasks()
            except tk.TclError as exc:
                messagebox.showerror("کپی بریف بصری", str(exc), parent=window)
                return
            messagebox.showinfo(
                "کپی شد", "بریف بصری کپی شد؛ می‌توانی آن را در ابزار تولید تصویر/ویدئو وارد کنی.",
                parent=window,
            )

        def save_draft():
            title = title_var.get().strip()
            content = editor.get("1.0", "end").strip()
            sources = [part.strip() for part in sources_var.get().split(",") if part.strip()]
            visual_brief = visual_brief_editor.get("1.0", "end").strip()
            try:
                if selected_id["value"]:
                    existing = self.operations.get_content_draft(selected_id["value"])
                    if not existing:
                        raise OperationsError("پیش‌نویس انتخاب‌شده دیگر وجود ندارد.")
                    if (
                        existing["title"], existing["body"], existing["sources"],
                        existing.get("visual_brief", ""),
                    ) != (title, content, sources, visual_brief):
                        self.operations.update_content_draft(
                            selected_id["value"], title=title, body=content,
                            sources=sources, visual_brief=visual_brief,
                        )
                    draft_id = selected_id["value"]
                else:
                    draft_id = self.operations.create_content_draft(
                        title=title, body=content, channel="eitaa", sources=sources,
                        visual_brief=visual_brief,
                    )
                    selected_id["value"] = draft_id
                refresh_tree(draft_id)
                messagebox.showinfo("ذخیره شد", "پیش‌نویس در کتابخانه محلی ذخیره شد.", parent=window)
                return True
            except (OperationsError, OSError) as exc:
                messagebox.showerror("ذخیره پیش‌نویس", str(exc), parent=window)
                return False

        def run_qa():
            if not save_draft():
                return
            if not selected_id["value"]:
                return
            dialog = tk.Toplevel(window)
            dialog.title("کنترل کیفیت محتوای کانال")
            dialog.geometry("520x470")
            dialog.transient(window)
            ttk.Label(dialog, text="چک‌لیست بازبینی مالک", style="Title.TLabel").pack(
                anchor="e", padx=16, pady=(14, 8)
            )
            ttk.Label(
                dialog, text="فقط مواردی را علامت بزن که واقعاً بررسی کرده‌ای.",
                style="Muted.TLabel",
            ).pack(anchor="e", padx=16, pady=(0, 4))
            ttk.Label(
                dialog,
                text="اگر نمونه‌کار فرضی در پست وجود دارد، باید عیناً با عبارت «این فعلاً توسط کارفرما نبوده و خودمون فرضی ساختیم» افشا شود؛ آن را پروژه مشتری معرفی نکن.",
                style="Muted.TLabel", wraplength=480, justify="right",
            ).pack(anchor="e", padx=16, pady=(0, 8))
            vars_by_key = {}
            for key, label in qa_labels.items():
                value = tk.BooleanVar(value=False)
                vars_by_key[key] = value
                ttk.Checkbutton(dialog, text=label, variable=value).pack(anchor="e", padx=16, pady=4)
            notes = tk.StringVar()
            ttk.Entry(dialog, textvariable=notes, justify="right").pack(fill="x", padx=16, pady=10)
            def submit_qa():
                checks = {key: value.get() for key, value in vars_by_key.items()}
                try:
                    self.operations.record_content_qa(
                        selected_id["value"], checks, notes=notes.get()
                    )
                except OperationsError as exc:
                    messagebox.showerror("ثبت QA", str(exc), parent=dialog)
                    return
                dialog.destroy()
                refresh_tree(selected_id["value"])
                messagebox.showinfo(
                    "نتیجه کنترل کیفیت",
                    "همه معیارها تأیید شدند." if all(checks.values())
                    else "محتوا مسدود شد؛ حداقل یک معیار هنوز تأیید نشده است.",
                    parent=window,
                )
            ttk.Button(dialog, text="ثبت نتیجه QA", command=submit_qa,
                       style="Accent.TButton").pack(pady=12)

        def plan_schedule():
            messagebox.showinfo(
                "زمان‌بندی موقتاً غیرفعال است",
                "تا زمانی که ایتایار روش مستند و بدون ارسال برای اثبات نوع کانال عمومی ارائه نکند، "
                "زمان‌بندی انتشار غیرفعال می‌ماند. پیش‌نویس و تقویم محتوایی محلی همچنان قابل استفاده‌اند.",
                parent=window,
            )

        def show_revision_history():
            if not selected_id["value"]:
                messagebox.showinfo("تاریخچه نسخه", "ابتدا یک پیش‌نویس را انتخاب کن.", parent=window)
                return
            history = self.operations.list_content_revisions(selected_id["value"])
            if not history:
                messagebox.showinfo("تاریخچه نسخه", "برای این پیش‌نویس هنوز نسخه بازنگری‌شده‌ای ثبت نشده است.", parent=window)
                return
            dialog = tk.Toplevel(window)
            dialog.title("تاریخچه نسخه‌های محتوا")
            dialog.geometry("900x620")
            dialog.transient(window)
            ttk.Label(dialog, text="نسخه‌های قبلی پیش‌نویس", style="Title.TLabel").pack(
                anchor="e", padx=16, pady=(14, 8)
            )
            tree_history = ttk.Treeview(
                dialog, columns=("date", "hash"), show="tree headings", height=8
            )
            tree_history.heading("#0", text="نسخه / عنوان")
            tree_history.heading("date", text="زمان ثبت")
            tree_history.heading("hash", text="SHA-256 متن قبلی")
            tree_history.column("#0", width=330, anchor="e")
            tree_history.column("date", width=180, anchor="center")
            tree_history.column("hash", width=320, anchor="w")
            tree_history.pack(fill="x", padx=16, pady=8)
            body_view = tk.Text(
                dialog, wrap="word", bg=PANEL, fg=TEXT, relief="solid",
                bd=1, padx=12, pady=10, font=("Segoe UI", 10), state="disabled",
            )
            body_view.pack(fill="both", expand=True, padx=16, pady=(4, 14))
            by_id = {}
            for item in history:
                iid = str(item["revision_no"])
                by_id[iid] = item
                tree_history.insert(
                    "", "end", iid=iid,
                    text=f"نسخه {item['revision_no']} — {item['title']}",
                    values=(item["created_at"][:16], item["body_sha256"]),
                )
            def show_previous(_event=None):
                selected = tree_history.selection()
                if not selected:
                    return
                item = by_id[selected[0]]
                body_view.configure(state="normal")
                body_view.delete("1.0", "end")
                visual_brief = item.get("visual_brief", "").strip()
                previous_content = (
                    f"بریف بصری (در متن منتشر نمی‌شود):\n{visual_brief}\n\n---\n\n"
                    if visual_brief else ""
                )
                body_view.insert("1.0", previous_content + item["body"])
                body_view.configure(state="disabled")
            tree_history.bind("<<TreeviewSelect>>", show_previous)
            first = tree_history.get_children()
            if first:
                tree_history.selection_set(first[0])
                show_previous()

        def open_content_calendar():
            calendar = tk.Toplevel(window)
            calendar.title("تقویم محتوایی کانال")
            calendar.geometry("1050x560")
            calendar.transient(window)
            ttk.Label(calendar, text="تقویم محتوایی کانال", style="Title.TLabel").pack(
                anchor="e", padx=16, pady=(14, 8)
            )
            ttk.Label(
                calendar,
                text="این تقویم فقط برنامه‌ریزی محتوایی محلی را نشان می‌دهد. ارسال زمان‌بندی‌شده ایتایار در این نسخه غیرفعال است؛ "
                     "برنامه‌های قدیمی ارسال در موعد مقرر اجرا نمی‌شوند و پیش از هر درخواست شبکه‌ای متوقف خواهند شد.",
                style="Muted.TLabel", wraplength=1000, justify="right",
            ).pack(anchor="e", padx=16, pady=(0, 10))
            calendar_tree = ttk.Treeview(
                calendar, columns=("date", "state", "qa", "result"),
                show="tree headings", height=15,
            )
            calendar_tree.heading("#0", text="محتوا")
            calendar_tree.heading("date", text="زمان")
            calendar_tree.heading("state", text="وضعیت انتشار")
            calendar_tree.heading("qa", text="QA")
            calendar_tree.heading("result", text="شناسه پیام")
            calendar_tree.column("#0", width=300, anchor="e")
            calendar_tree.column("date", width=180, anchor="center")
            calendar_tree.column("state", width=260, anchor="center")
            calendar_tree.column("qa", width=150, anchor="center")
            calendar_tree.column("result", width=180, anchor="center")
            calendar_tree.pack(fill="both", expand=True, padx=16, pady=8)
            state_labels = {
                "internal": "فقط تقویم",
                "ready": "ارسال غیرفعال؛ فقط سابقه محلی",
                "sending": "وضعیت قدیمی؛ ارسال غیرفعال",
                "published": "وضعیت ثبت‌شده قبلی",
                "ambiguous": "نتیجه نامشخص",
                "failed": "متوقف",
                "expired": "منقضی",
            }
            for item in self.operations.list_content_calendar():
                state_label = state_labels.get(
                    item["publication_state"], item["publication_state"]
                )
                if item["publication_state"] == "ready":
                    state_label = (
                        "ارسال غیرفعال در این نسخه"
                        if item.get("owner_approved") == 1
                        else "فاقد تأیید مالک؛ ارسال غیرفعال"
                    )
                qa_label = {
                    "draft": "پیش‌نویس",
                    "needs_review": "نیازمند QA دستی",
                    "passed": "QA موفق",
                    "blocked": "مسدود",
                }.get(item["qa_status"], item["qa_status"])
                if (
                    item["qa_status"] == "needs_review"
                    and item.get("claim_review_required") == 1
                ):
                    qa_label = "آماده تأیید نهایی"
                calendar_tree.insert(
                    "", "end", iid=item["id"], text=item["title"],
                    values=(
                        item["scheduled_at"],
                        state_label,
                        qa_label,
                        item["published_message_id"] or "—",
                    ),
                )

            def cancel_selected():
                selected = calendar_tree.selection()
                if not selected:
                    return
                if not messagebox.askyesno(
                    "لغو زمان‌بندی",
                    "این برنامه از تقویم حذف شود و در موعد مقرر ارسال نشود؟",
                    parent=calendar,
                ):
                    return
                try:
                    self.operations.cancel_content_schedule(selected[0])
                except OperationsError as exc:
                    messagebox.showerror("لغو ناموفق", str(exc), parent=calendar)
                    return
                calendar.destroy()
                open_content_calendar()

            ttk.Button(
                calendar, text="لغو برنامه انتخاب‌شده",
                command=cancel_selected,
            ).pack(anchor="e", padx=16, pady=10)


        ttk.Button(left, text="پیش‌نویس جدید", command=new_draft).pack(fill="x", pady=(8, 4))
        ttk.Button(left, text="تقویم محتوا", command=open_content_calendar).pack(fill="x", pady=4)
        ttk.Button(right, text="ذخیره پیش‌نویس", command=save_draft,
                   style="Accent.TButton").pack(anchor="e", pady=(4, 4))
        controls = ttk.Frame(right)
        controls.pack(fill="x", pady=4)
        ttk.Button(controls, text="QA دستی", command=run_qa).pack(side="right", padx=4)
        ttk.Button(controls, text="تاریخچه نسخه‌ها", command=show_revision_history).pack(side="right", padx=4)
        ttk.Button(
            controls, text="زمان‌بندی انتشار (موقتاً غیرفعال)",
            command=plan_schedule, state="disabled",
        ).pack(side="right", padx=4)
        ttk.Label(
            controls,
            text="انتشار فوری فقط پس از بررسی اتصال، تأیید کانال در پنل ایتایار و تأیید نهایی مالک فعال است؛ زمان‌بندی خودکار غیرفعال است.",
            style="Muted.TLabel", wraplength=420, justify="right",
        ).pack(side="left", padx=6)
        ttk.Button(controls, text="افزودن رسانه", command=add_media).pack(side="right", padx=4)
        ttk.Button(controls, text="مشاهده رسانه انتخاب‌شده", command=preview_media).pack(side="right", padx=4)
        ttk.Button(controls, text="حذف رسانه", command=remove_media).pack(side="right", padx=4)

        def request_channel_publication():
            if not save_draft():
                return
            if not selected_id["value"]:
                return
            draft = self.operations.get_content_draft(selected_id["value"])
            if not self.operations.content_is_ready_for_owner_approval(draft):
                messagebox.showwarning(
                    "بازبینی لازم است",
                    "برای ارسال، پیش‌نویس باید از بازبینی خودکار ادعاها عبور کرده باشد "
                    "یا چک‌لیست دستی QA آن کامل شده باشد.",
                    parent=window,
                )
                return
            try:
                self.operations.validate_content_disclosure(selected_id["value"])
                self.operations.validate_content_claim_review(selected_id["value"])
            except OperationsError as exc:
                messagebox.showerror("بازبینی محتوا", str(exc), parent=window)
                return
            channel = self.store.get_setting("eitaayar_channel_id", "")
            if not channel or not self.eitaayar_token_store.path.is_file():
                messagebox.showwarning(
                    "اتصال ایتایار آماده نیست",
                    "ابتدا در تنظیم هوش مصنوعی، توکن ایتایار و شناسه کانال را ذخیره و اتصال را آزمایش کن.",
                    parent=window,
                )
                return
            try:
                channel = self._require_verified_eitaayar_channel(channel)
            except EitaaYarError as exc:
                messagebox.showwarning("اتصال کانال آماده نیست", str(exc), parent=window)
                return
            assets = self.operations.list_content_assets(selected_id["value"])
            if len(assets) > 1:
                messagebox.showwarning(
                    "تعداد رسانه‌ها",
                    "این مرحله فعلاً یک رسانه برای هر پست می‌فرستد. یک رسانه را نگه دار یا بقیه را حذف کن.",
                    parent=window,
                )
                return
            if assets:
                if len(draft["body"]) > 1000:
                    messagebox.showwarning(
                        "متن زیرنویس طولانی است",
                        "برای ارسال همراه رسانه، متن باید حداکثر ۱۰۰۰ نویسه باشد. متن را کوتاه کن یا رسانه را جداگانه منتشر کن.",
                        parent=window,
                    )
                    return
                if not all(self.operations.verify_content_asset(asset) for asset in assets):
                    messagebox.showerror("تمامیت رسانه", "هش رسانه تغییر کرده است؛ ارسال مسدود شد.", parent=window)
                    return
            try:
                channel = EitaaYarClient.validate_chat_id(channel)
                approval_id = self.store.add_approval(
                    destination=f"eitaayar:{channel}",
                    message=draft["body"],
                    attachments=[asset["stored_path"] for asset in assets],
                )
            except (ValueError, EitaaYarError) as exc:
                messagebox.showerror("آماده‌سازی انتشار", str(exc), parent=window)
                return
            self.refresh()
            approval = next(
                (item for item in self.store.list_approvals() if item["id"] == approval_id),
                None,
            )
            if approval:
                self._show_approval_popup(approval)

        ttk.Button(
            controls, text="ارسال به کانال ایتا",
            command=request_channel_publication, style="Accent.TButton",
        ).pack(side="right", padx=4)
        tree.bind("<<TreeviewSelect>>", load_selected)
        refresh_tree()

    def _create_mission(self, scope: str, title: str = "", brief: str = "", attachments=()):
        try:
            mission_id = self.missions.create(
                scope=scope, title=title, brief=brief, attachment_paths=list(attachments),
            )
        except (MissionError, OSError) as exc:
            messagebox.showerror("ثبت مأموریت ناموفق بود", str(exc), parent=self.root)
            return None
        self.refresh_missions()
        self.refresh()
        if self._dispatch_mission(mission_id):
            self.refresh_missions()
            self.mission_status.configure(text="پرامپت مأموریت محتوایی برای سرویس وب آماده شد؛ پاسخ را پس از اجرا در ویترین ثبت کن.")
        else:
            self.mission_status.configure(text="مأموریت محتوایی در صف امن باقی ماند؛ آماده‌سازی پرامپت انجام نشد.")
        return mission_id

    def open_content_reference_intake(self):
        window = tk.Toplevel(self.root)
        window.title("تولید محتوای کانال با مستندات مرجع")
        window.geometry("820x660")
        window.minsize(700, 560)
        window.configure(bg=BG)
        window.transient(self.root)
        ttk.Label(
            window, text="تولید محتوا با مستندات مرجع",
            style="Title.TLabel",
        ).pack(anchor="e", padx=20, pady=(18, 4))
        ttk.Label(
            window,
            text=(
                "راهنمای برند، متن‌های مرجع یا مستندات مرتبط را اضافه کن؛ "
                "ویترین موضوع و مراحل تولید محتوا را خودش انتخاب می‌کند. عنوان و توضیح تکمیلی اختیاری‌اند."
            ),
            style="Muted.TLabel", justify="right", wraplength=760,
        ).pack(anchor="e", fill="x", padx=20, pady=(0, 12))

        form = ttk.Frame(window, style="Panel.TFrame", padding=16)
        form.pack(fill="both", expand=True, padx=18, pady=6)
        ttk.Label(form, text="عنوان اختیاری", style="Section.TLabel").pack(anchor="e")
        title_var = tk.StringVar()
        ttk.Entry(form, textvariable=title_var, justify="right").pack(fill="x", pady=(6, 12))
        ttk.Label(form, text="توضیح تکمیلی (اختیاری)", style="Section.TLabel").pack(anchor="e")
        brief = tk.Text(
            form, height=8, wrap="word", bg=PANEL, fg=TEXT, insertbackground=TEXT,
            selectbackground="#BFDBFE", relief="solid", bd=1, highlightthickness=1,
            highlightbackground=BORDER, padx=12, pady=10, font=("Segoe UI", 10),
        )
        brief.pack(fill="both", expand=True, pady=(6, 12))
        attachments: list[str] = []
        files_label = ttk.Label(form, text="هنوز مستندی انتخاب نشده است.", style="Muted.TLabel")
        files_label.pack(anchor="e", fill="x")

        def choose_files():
            selected = filedialog.askopenfilenames(
                parent=window,
                title="انتخاب مستندات محتوایی",
                filetypes=[
                    ("مستند Word", "*.docx"),
                    ("فایل‌های متنی UTF-8", "*.md *.txt *.csv *.json *.yaml *.yml *.xml *.html"),
                ],
            )
            if not selected:
                return
            try:
                total_chars = self.web_handoff.measure_attachment_context(list(selected))
            except WebAIHandoffError as exc:
                messagebox.showwarning("مستند پشتیبانی‌نشده", str(exc), parent=window)
                return
            attachments[:] = list(selected)
            files_label.configure(
                text=f"{'، '.join(Path(path).name for path in attachments)} — "
                     f"مجموع متن: {total_chars:,} نویسه"
            )

        file_row = ttk.Frame(form, style="Panel.TFrame")
        file_row.pack(fill="x", pady=(8, 8))
        ttk.Button(file_row, text="افزودن مستندات", command=choose_files).pack(side="right")
        ttk.Label(
            file_row,
            text="DOCX تا ۲۰ مگابایت؛ متن UTF-8 تا ۲ مگابایت؛ هر فایل ۴۰هزار و مجموع ۱۰۰هزار نویسه",
            style="Muted.TLabel",
        ).pack(side="right", padx=10)
        ttk.Label(
            form,
            text=(
                "فقط متن استخراج‌شده وارد پرامپت ChatGPT Web می‌شود؛ فایل خام به API ارسال نمی‌شود. "
                "پس از آماده‌شدن پرامپت، ارسال آن در صفحه وب همچنان با اقدام مالک انجام می‌شود."
            ),
            style="Muted.TLabel", justify="right", wraplength=740,
        ).pack(anchor="e", fill="x", pady=(4, 0))

        def submit():
            if not attachments:
                messagebox.showwarning(
                    "مستند لازم است", "حداقل یک مستند پشتیبانی‌شده انتخاب کن.", parent=window
                )
                return
            extra_brief = brief.get("1.0", "end").strip()
            profile_brief = self.operations.channel_profile_brief()
            combined_brief = profile_brief
            if extra_brief:
                combined_brief = (
                    f"{profile_brief}\n\nتوضیح تکمیلی مالک:\n{extra_brief}"
                    if profile_brief else extra_brief
                )
            try:
                mission_id = self.missions.create(
                    scope="channel_content",
                    title=title_var.get().strip() or "تولید محتوا با مستندات مرجع",
                    brief=combined_brief,
                    attachment_paths=list(attachments),
                )
            except (MissionError, OSError) as exc:
                messagebox.showerror("ثبت مأموریت محتوایی ناموفق بود", str(exc), parent=window)
                return
            window.destroy()
            self.refresh_missions()
            self.refresh()
            if self.mission_tree.exists(mission_id):
                self.mission_tree.selection_set(mission_id)
                self.mission_tree.focus(mission_id)
                self.show_mission_detail()
            self._collect_public_research_before_approval(mission_id, for_groq=False)

        ttk.Button(
            window, text="آماده‌سازی مأموریت محتوایی",
            command=submit, style="Accent.TButton",
        ).pack(pady=14)

    def open_project_intake(self):
        window = tk.Toplevel(self.root)
        window.title("سپردن پروژه به ویترین")
        window.geometry("820x680")
        window.minsize(700, 560)
        window.configure(bg=BG)
        window.transient(self.root)
        ttk.Label(window, text="پروژه را به ویترین بسپار", style="Title.TLabel").pack(
            anchor="e", padx=20, pady=(18, 4)
        )
        ttk.Label(
            window,
            text="هدف، نتیجه مورد انتظار، محدودیت‌ها و معیار تحویل را بنویس. مستندات اختیاری‌اند؛ ویترین باید آن‌ها را در تحلیل پروژه لحاظ کند.",
            style="Muted.TLabel", justify="right", wraplength=760,
        ).pack(anchor="e", fill="x", padx=20, pady=(0, 12))

        form = ttk.Frame(window, style="Panel.TFrame", padding=16)
        form.pack(fill="both", expand=True, padx=18, pady=6)
        ttk.Label(form, text="نام پروژه", style="Section.TLabel").pack(anchor="e")
        title_var = tk.StringVar()
        ttk.Entry(form, textvariable=title_var, justify="right").pack(fill="x", pady=(6, 12))
        ttk.Label(form, text="شرح پروژه و نتیجه‌ای که باید تحویل بگیری", style="Section.TLabel").pack(anchor="e")
        brief = tk.Text(
            form, height=13, wrap="word", bg=PANEL, fg=TEXT, insertbackground=TEXT,
            selectbackground="#BFDBFE", relief="solid", bd=1, highlightthickness=1,
            highlightbackground=BORDER, padx=12, pady=10, font=("Segoe UI", 10),
        )
        brief.pack(fill="both", expand=True, pady=(6, 12))
        attachments: list[str] = []
        files_label = ttk.Label(form, text="هنوز فایلی انتخاب نشده است.", style="Muted.TLabel")
        files_label.pack(anchor="e", fill="x")
        def choose_files():
            selected = filedialog.askopenfilenames(
                parent=window, title="انتخاب مستندات پروژه",
                filetypes=[("همه فایل‌ها", "*.*")],
            )
            if selected:
                attachments[:] = list(selected)
                files_label.configure(text="، ".join(Path(x).name for x in attachments))
        file_row = ttk.Frame(form, style="Panel.TFrame")
        file_row.pack(fill="x", pady=(8, 12))
        ttk.Button(file_row, text="افزودن مستندات", command=choose_files).pack(side="right")
        ttk.Label(
            file_row, text="فایل‌های انتخاب‌شده به فضای محلی ویترین کپی و هش‌گذاری می‌شوند.",
            style="Muted.TLabel",
        ).pack(side="right", padx=10)
        def submit():
            description = brief.get("1.0", "end").strip()
            if not description:
                messagebox.showwarning("شرح پروژه لازم است", "هدف و نتیجه مورد انتظار پروژه را بنویس.", parent=window)
                return
            mission_id = self._create_mission(
                "custom_project", title=title_var.get(), brief=description,
                attachments=tuple(attachments),
            )
            if mission_id:
                window.destroy()
        ttk.Button(
            window, text="ثبت پروژه و آماده‌سازی برنامه اجرا",
            command=submit, style="Accent.TButton",
        ).pack(pady=14)

    def refresh_missions(self):
        if not hasattr(self, "mission_tree"):
            return
        for item in self.mission_tree.get_children():
            self.mission_tree.delete(item)
        labels = {
            "waiting_for_executor": "در صف اجرا",
            "waiting_for_web_response": "منتظر پاسخ هوش مصنوعی وب",
            "running": "در حال اجرا", "blocked": "متوقف / نیازمند رفع مانع",
            "completed": "تحویل‌شده", "failed": "نیازمند بررسی",
        }
        self._mission_cache = [item for item in self.missions.list_runs() if item["scope"] in SUPPORTED_MISSION_SCOPES]
        for mission in self._mission_cache:
            scope_label = MISSION_SCOPES.get(mission["scope"], mission["scope"])
            self.mission_tree.insert(
                "", "end", iid=mission["id"],
                values=(labels.get(mission["status"], mission["status"]),
                        scope_label, mission["created_at"][:16], mission["title"]),
            )
        if self._mission_cache:
            latest = self._mission_cache[0]
            status_text = labels.get(latest["status"], latest["status"])
            self.mission_status.configure(
                text=f"آخرین مأموریت: {status_text} — {latest['title']}"
            )
        else:
            self.mission_status.configure(text="آماده دریافت کار محتوایی؛ هنوز محتوایی ثبت نشده است.")
        self.mission_detail.configure(text="برای دیدن شرح، وضعیت و خروجی، یک مأموریت را انتخاب کن." if self._mission_cache else "هنوز مأموریتی ثبت نشده است.")

    def show_mission_detail(self, _event=None):
        selected = self.mission_tree.selection()
        if not selected:
            return
        mission = self.missions.get(selected[0])
        if not mission:
            return
        attachments = "\n".join(
            f"• {item['name']} — SHA-256: {item['sha256'][:16]}…"
            for item in mission["attachments"]
        ) or "بدون پیوست"
        plan = "\n".join(f"• {item}" for item in mission["plan"])
        step_rows = self.store.db.execute(
            "SELECT result FROM mission_steps WHERE mission_id=? AND result<>'' ORDER BY sequence",
            (mission["id"],),
        ).fetchall()
        result_text = "\n".join(row["result"] for row in step_rows)
        detail = (
            f"شرح: {mission['brief'] or 'مأموریت کلی بر اساس حوزه انتخابی'}\n"
            f"وضعیت: {mission['status']}\n"
            f"مانع فعلی: {mission['blocker'] or 'بدون مانع ثبت‌شده'}\n"
            f"مستندات:\n{attachments}\n"
            f"برنامه اولیه:\n{plan}\n"
            f"نتیجه / مرجع تحویل:\n{result_text or 'هنوز خروجی ثبت نشده است.'}"
        )
        self.mission_detail.configure(text=detail)

    def _tasks_tab(self):
        top = ttk.Frame(self.tasks)
        top.pack(fill="x", pady=(0, 12))
        ttk.Label(top, text="فعالیت‌ها و خروجی‌ها", style="Title.TLabel").pack(side="right")
        self.task_count = ttk.Label(top, text="۰ فعالیت", style="Muted.TLabel")
        self.task_count.pack(side="left")
        ttk.Label(
            self.tasks,
            text="این صفحه برای مشاهده گزارش فعالیت‌هایی است که ویترین تولید می‌کند؛ لازم نیست کارها را دستی تعریف یا وضعیتشان را مدیریت کنی.",
            style="Muted.TLabel", justify="right", wraplength=1000,
        ).pack(anchor="e", fill="x", pady=(0, 12))
        self.task_tree = ttk.Treeview(self.tasks, columns=("status", "created", "details"),
                                      show="headings")
        for key, title, width in [("status", "وضعیت", 120), ("created", "زمان ثبت", 170),
                                  ("details", "شرح و نتیجه", 650)]:
            self.task_tree.heading(key, text=title)
            self.task_tree.column(key, width=width, anchor="e")
        self.task_tree.pack(fill="both", expand=True)

    def _connections_tab(self):
        ttk.Label(self.connections, text="اتصال‌های دستیار محتوا", style="Title.TLabel").pack(anchor="e", pady=(4, 8))
        ttk.Label(
            self.connections,
            text="ویترین از همان نصب Firefox ویندوز استفاده می‌کند. به‌صورت پیش‌فرض نمایه پیش‌فرض فعلی Firefox انتخاب می‌شود تا نشست واردشده حساب‌ها حفظ شود؛ اگر جداسازی مرورگر را ترجیح می‌دهی، می‌توانی نمایه مستقلی مثل Vitrin-AI انتخاب کنی.\n"
                 "ویترین Firefox دیگری نصب نمی‌کند و به کوکی‌ها، رمزها یا توکن‌های ذخیره‌شده دسترسی نمی‌گیرد.",
            justify="right", style="Muted.TLabel", wraplength=900
        ).pack(anchor="e", fill="x", pady=(0, 18))

        ttk.Label(
            self.connections,
            text="برای شروع، روی «باز کردن ایتا وب» یا «اتصال و بررسی حساب ChatGPT» بزن. اگر در نمایه پیش‌فرض Firefox از قبل وارد حساب شده‌ای، همان نشست استفاده می‌شود. در غیر این صورت خودت در صفحه رسمی وارد شو؛ ویترین رمز یا کد ورود را دریافت نمی‌کند.",
            justify="right", style="Muted.TLabel", wraplength=900,
        ).pack(anchor="e", fill="x", pady=(0, 18))

        ttk.Label(self.connections, text="سرویس‌ها", style="Section.TLabel").pack(anchor="e", pady=(24, 8))
        row = ttk.Frame(self.connections)
        row.pack(anchor="e", pady=8)
        ttk.Button(row, text="باز کردن ایتا وب", command=lambda: self.open_browser(EITAA_WEB),
                   style="Accent.TButton").pack(side="right", padx=5)
        ttk.Button(row, text="باز کردن سرویس هوش مصنوعی منتخب",
                   command=self.open_selected_ai_provider).pack(side="right", padx=5)

        channel_card = ttk.Frame(self.connections, padding=18, style="TFrame")
        channel_card.pack(fill="x", pady=(16, 6))
        ttk.Label(channel_card, text="اتصال کانال ایتا", style="Section.TLabel").pack(anchor="e")
        ttk.Label(
            channel_card,
            text="Firefox فقط برای ورود دستی و بررسی محدودِ سربرگ صفحه ایتا استفاده می‌شود. اتصال ایتایار جداگانه است؛ getMe هویت بات و صفحه عمومی وجود صفحه را نشان می‌دهد، اما نوع مقصد API را ثابت نمی‌کند. انتشار متن و فایل و زمان‌بندی در این نسخه غیرفعال‌اند.",
            style="Muted.TLabel", justify="right", wraplength=900,
        ).pack(anchor="e", fill="x", pady=(6, 12))
        channel_actions = ttk.Frame(channel_card)
        channel_actions.pack(fill="x")
        ttk.Button(
            channel_actions, text="باز کردن ایتا وب",
            command=lambda: self.open_browser(EITAA_WEB), style="Accent.TButton",
        ).pack(side="right", padx=5)
        ttk.Button(
            channel_actions, text="تنظیم اتصال ایتایار",
            command=self.show_eitaayar_settings,
        ).pack(side="right", padx=5)
        self.channel_connection_status = ttk.Label(
            channel_card, text="در حال خواندن وضعیت اتصال ایتایار…",
            style="Muted.TLabel", justify="right", wraplength=900,
        )
        self.channel_connection_status.pack(anchor="e", fill="x", pady=(10, 0))
        self._refresh_eitaayar_channel_status()


    def _default_eitaayar_channel_id(self) -> str:
        configured = self.store.get_setting("eitaayar_channel_id", "")
        if configured:
            return configured
        return self.operations.get_channel_profile().get("public_channel_username", "")

    def _eitaayar_verification_revision(self) -> int:
        try:
            return max(0, int(self.store.get_setting("eitaayar_verification_revision", "0")))
        except (TypeError, ValueError):
            return 0

    def _invalidate_eitaayar_verification(self) -> int:
        """Advance the settings generation and invalidate every prior no-send check."""
        revision = self._eitaayar_verification_revision() + 1
        self.store.set_setting("eitaayar_verification_revision", str(revision))
        self.store.set_setting("eitaayar_verified_channel", "")
        self.store.set_setting("eitaayar_verified_revision", "")
        self.store.set_setting("eitaayar_verified_token_sha256", "")
        self.store.set_setting("eitaayar_diagnostic_channel", "")
        self.store.set_setting("eitaayar_diagnostic_revision", "")
        self.store.set_setting("eitaayar_diagnostic_token_sha256", "")
        self.store.set_setting("eitaayar_attested_channel", "")
        self.store.set_setting("eitaayar_attested_revision", "")
        self.store.set_setting("eitaayar_attested_token_sha256", "")
        return revision

    def _eitaayar_verification_is_current(self, channel: str) -> bool:
        try:
            normalized = EitaaYarClient.validate_chat_id(channel)
        except EitaaYarError:
            return False
        try:
            configured = EitaaYarClient.validate_chat_id(
                self.store.get_setting("eitaayar_channel_id", "")
            )
        except EitaaYarError:
            return False
        if configured != normalized:
            return False
        if self.store.get_setting("eitaayar_diagnostic_channel", "") != normalized:
            return False
        revision = str(self._eitaayar_verification_revision())
        if self.store.get_setting("eitaayar_diagnostic_revision", "").strip() != revision:
            return False
        token_store = getattr(self, "eitaayar_token_store", None)
        token_path = getattr(token_store, "path", None)
        if token_path is None or not token_path.is_file():
            return False
        try:
            token = token_store.load()
        except (EitaaYarError, OSError):
            return False
        fingerprint = hashlib.sha256(token.encode("utf-8")).hexdigest()
        return fingerprint == self.store.get_setting("eitaayar_diagnostic_token_sha256", "").strip()

    def _eitaayar_channel_attestation_is_current(self, channel: str) -> bool:
        try:
            normalized = EitaaYarClient.validate_chat_id(channel)
            configured = EitaaYarClient.validate_chat_id(
                self.store.get_setting("eitaayar_channel_id", "")
            )
        except EitaaYarError:
            return False
        if normalized != configured:
            return False
        attestation_var = getattr(self, "eitaayar_channel_attestation_var", None)
        if attestation_var is not None and not bool(attestation_var.get()):
            return False
        revision = str(self._eitaayar_verification_revision())
        if self.store.get_setting("eitaayar_attested_channel", "") != normalized:
            return False
        if self.store.get_setting("eitaayar_attested_revision", "") != revision:
            return False
        token_store = getattr(self, "eitaayar_token_store", None)
        token_path = getattr(token_store, "path", None)
        if token_path is None or not token_path.is_file():
            return False
        try:
            token = token_store.load()
        except (EitaaYarError, OSError):
            return False
        fingerprint = hashlib.sha256(token.encode("utf-8")).hexdigest()
        return fingerprint == self.store.get_setting("eitaayar_attested_token_sha256", "")

    def _require_verified_eitaayar_channel(self, channel: str) -> str:
        """Require current diagnostics and the owner's explicit public-channel attestation."""
        normalized = EitaaYarClient.validate_chat_id(channel)
        configured = EitaaYarClient.validate_chat_id(
            self.store.get_setting("eitaayar_channel_id", "")
        )
        if configured != normalized:
            raise EitaaYarError("مقصد با نام کاربری عمومی کانال ذخیره‌شده یکسان نیست.")
        if not self._eitaayar_verification_is_current(normalized):
            raise EitaaYarError(
                "ابتدا بررسی بدون ارسال getMe و صفحه عمومی همین کانال را با توکن فعلی اجرا کن."
            )
        if not self._eitaayar_channel_attestation_is_current(normalized):
            raise EitaaYarError(
                "برای فعال‌سازی انتشار، در تنظیمات تأیید کن که همین مقصد در فهرست کانال‌های پنل ایتایار ثبت شده "
                "و کانال عمومی ویترین است، نه گروه یا حساب شخصی."
            )
        return normalized

    def _refresh_eitaayar_channel_status(self):
        label = getattr(self, "channel_connection_status", None)
        if label is None:
            return
        token_path = getattr(getattr(self, "eitaayar_token_store", None), "path", None)
        token_saved = bool(token_path and token_path.is_file())
        channel = self.store.get_setting("eitaayar_channel_id", "")
        if not token_saved:
            detail = "وضعیت اتصال: توکن ایتایار هنوز در این رایانه ثبت نشده است."
        elif not channel:
            detail = "توکن ایتایار ذخیره شده؛ نام کاربری عمومی کانال را ثبت کن."
        elif not self._eitaayar_verification_is_current(channel):
            detail = (
                f"توکن و مقصد @{channel.lstrip('@')} ذخیره شده‌اند؛ ابتدا بررسی بدون ارسال getMe و صفحه عمومی را اجرا کن."
            )
        elif not self._eitaayar_channel_attestation_is_current(channel):
            detail = (
                f"اتصال و صفحه عمومی @{channel.lstrip('@')} فقط برای تشخیص بررسی شده‌اند؛ "
                "تأیید مالک درباره ثبت همین کانال در پنل ایتایار ذخیره نشده است. "
                "انتشار در این نسخه، حتی پس از تأیید مالک، غیرفعال می‌ماند."
            )
        else:
            detail = (
                f"بررسی getMe، صفحه عمومی و تأیید مالک برای @{channel.lstrip('@')} ثبت شده‌اند؛ "
                "این موارد فقط تشخیصی‌اند و مجوز انتشار ایجاد نمی‌کنند. "
                "ارسال متن و فایل ایتایار در این نسخه غیرفعال است."
            )
        label.configure(text=detail)

    def _set_eitaa_connection_status(self, text: str) -> None:
        """Update every visible Firefox connection status without blocking the UI."""
        for name in ("home_channel_connection_status",):
            label = getattr(self, name, None)
            if label is None:
                continue
            try:
                label.configure(text=text)
            except tk.TclError:
                pass

    def _set_eitaa_connect_buttons(self, *, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        for button in tuple(getattr(self, "_eitaa_connect_buttons", ())):
            try:
                button.configure(state=state)
            except tk.TclError:
                pass

    def start_eitaa_automation(self):
        """Open the controlled Firefox profile and verify its live Marionette bridge off the UI thread."""
        if getattr(self, "_eitaa_connecting", False):
            return
        self._eitaa_connecting = True
        self._eitaa_connect_generation = getattr(self, "_eitaa_connect_generation", 0) + 1
        generation = self._eitaa_connect_generation
        self._set_eitaa_connect_buttons(busy=True)
        self._set_eitaa_connection_status(
            "در حال آماده‌سازی Firefox با نمایه انتخاب‌شده و برقراری اتصال کنترل‌شده؛ پنجره ویترین قابل استفاده می‌ماند…"
        )
        try:
            threading.Thread(
                target=self._eitaa_connection_worker,
                args=(generation, True),
                name="Vitrin-Eitaa-Connection",
                daemon=True,
            ).start()
        except RuntimeError as exc:
            self._finish_eitaa_connection_check(generation, None, f"شروع بررسی اتصال ناموفق بود: {exc}")

    def verify_eitaa_channel_connection(self):
        """Check the already-open controlled Firefox session without launching another browser."""
        if getattr(self, "_eitaa_connecting", False):
            return
        self._eitaa_connecting = True
        self._eitaa_connect_generation = getattr(self, "_eitaa_connect_generation", 0) + 1
        generation = self._eitaa_connect_generation
        self._set_eitaa_connect_buttons(busy=True)
        self._set_eitaa_connection_status("در حال بررسی نشست واقعی Firefox و وضعیت صفحه ایتا…")
        try:
            threading.Thread(
                target=self._eitaa_connection_worker,
                args=(generation, False),
                name="Vitrin-Eitaa-Verification",
                daemon=True,
            ).start()
        except RuntimeError as exc:
            self._finish_eitaa_connection_check(generation, None, f"شروع بررسی اتصال ناموفق بود: {exc}")

    def _verify_eitaa_channel_connection(self, attempt: int = 0):
        """Backward-compatible entry point for a one-shot connection verification."""
        self.verify_eitaa_channel_connection()

    def _eitaa_connection_worker(self, generation: int, open_browser: bool) -> None:
        snapshot = None
        error = None
        try:
            if open_browser and not self.browser.open_eitaa_automation():
                raise EitaaConnectionError(
                    self.browser.last_error or "Firefox نتوانست در حالت کنترل‌شده باز شود."
                )
            attempts = 19 if open_browser else 1
            last_error = None
            for attempt in range(attempts):
                client = MarionetteClient(timeout=0.8)
                try:
                    client.connect()
                    client.start_session()
                    snapshot = inspect_eitaa_channel_page(client)
                    last_error = None
                    break
                except (EitaaConnectionError, EitaaPageError, OSError, ValueError) as exc:
                    last_error = exc
                finally:
                    client.end_session()
                if attempt + 1 < attempts:
                    time.sleep(0.5)
            if snapshot is None:
                if not open_browser:
                    raise EitaaConnectionError(
                        "نشست کنترل‌شده Firefox پیدا نشد یا صفحه رسمی ایتا آماده نیست. "
                        "ابتدا «اتصال امن به ایتا» را اجرا کن."
                    ) from last_error
                raise EitaaConnectionError(
                    "Firefox باز شد، اما اتصال کنترل‌شده یا صفحه ایتا در مهلت تعیین‌شده آماده نشد. "
                    + (str(last_error) if last_error else "")
                ) from last_error
        except Exception as exc:
            error = str(exc)

        if getattr(self, "_closing", False):
            return
        try:
            self.root.after(
                0,
                lambda: self._finish_eitaa_connection_check(generation, snapshot, error),
            )
        except tk.TclError:
            pass

    def _finish_eitaa_connection_check(self, generation: int, snapshot, error: str | None) -> None:
        if getattr(self, "_closing", False):
            return
        if generation != getattr(self, "_eitaa_connect_generation", generation):
            return
        self._eitaa_connecting = False
        self._set_eitaa_connect_buttons(busy=False)
        if error:
            self._set_eitaa_connection_status("اتصال واقعی برقرار نشد: " + error)
            return

        if snapshot["login_required"]:
            detail = (
                "اتصال کنترل‌گر Firefox برقرار است؛ اما ورود به ایتا انجام نشده. "
                "در پنجره Firefox فقط خودت وارد حساب شو، سپس «بررسی اتصال و کانال» را بزن."
            )
        elif snapshot["channel_verified"]:
            detail = (
                f"کنترل‌گر متصل است و نشانه‌های صفحه کانال شناسایی شد: «{snapshot['channel_title']}». "
                "عنوان و مقصد را خودت با کانال موردنظر تطبیق بده. هیچ پیام خصوصی یا متن پیام خوانده نشده است."
            )
        elif snapshot["chat_header_visible"]:
            detail = (
                f"اتصال Firefox و ایتا برقرار است؛ صفحه گفتگو «{snapshot['channel_title']}» باز است، "
                "اما نوع کانال از ساختار صفحه تأیید نشد. هیچ محتوای پیام خوانده نشد."
            )
        elif snapshot["app_shell_visible"]:
            detail = (
                "اتصال Firefox و نشست ایتا برقرار است؛ هنوز کانال مشخصی باز نیست. "
                "کانال موردنظر را در Firefox باز کن و دوباره بررسی را بزن."
            )
        else:
            detail = (
                "Firefox به ایتا وصل شده، اما ورود یا محیط اصلی ایتا از نشانه‌های قابل‌مشاهده تأیید نشد. "
                "صفحه رسمی را بررسی و دوباره امتحان کن."
            )
        self._set_eitaa_connection_status("وضعیت: " + detail)

    def _refresh_firefox_profiles(self):
        profiles = self.browser.refresh_profiles()
        names = [profile.name for profile in profiles]
        self.profile_combo["values"] = names
        if self.browser.profile_name in names:
            self.profile_choice.set(self.browser.profile_name)
        else:
            self.profile_choice.set("")
        if self.browser.profile_name not in names:
            if names:
                self.profile_status.configure(
                    text=f"نمایه ثبت‌شده «{self.browser.profile_name}» در Firefox پیدا نشد. "
                         "یک نمایه موجود را انتخاب کن یا از مدیر Firefox نمایه Vitrin-AI بساز؛ "
                         "ویترین خودکار به نمایه دیگری جابه‌جا نمی‌شود."
                )
            else:
                self.profile_status.configure(
                    text="هیچ نمایه‌ای از نصب فعلی Firefox پیدا نشد. مدیر نمایه‌ها را باز کنید و پس از ساخت/انتخاب، فهرست را تازه‌سازی کنید."
                )
            return
        selected = self.profile_choice.get()
        details = next((p for p in profiles if p.name == selected), None)
        if details:
            self.profile_status.configure(
                text=f"Firefox شناسایی شد. نمایه انتخابی: {details.name}\nمسیر نمایه: {details.path}\n"
                     "اگر این همان نمایه‌ای است که می‌خواهی ویترین استفاده کند، «ثبت نمایه انتخاب‌شده» را بزن."
            )

    def _open_firefox_profile_manager(self):
        if self.browser.open_profile_manager():
            messagebox.showinfo(
                "مدیر نمایه‌های Firefox",
                "مدیر نمایه‌های همان Firefox نصب‌شده باز شد.\n\n"
                "اگر نمایه موجودی داری، لازم نیست نمایه جدید بسازی؛ مدیر را ببند، فهرست را تازه کن و همان نمایه را در ویترین انتخاب کن.\n"
                "برای ساخت نمایه اختصاصی: Create Profile را انتخاب کنید، نام Vitrin-AI را وارد کنید و مراحل را تا پایان ادامه دهید.\n"
                "سپس به ویترین برگردید و «به‌روزرسانی فهرست» را بزنید. نمایه شخصی فعلی خود را حذف یا تغییر ندهید.",
                parent=self.root,
            )
        else:
            messagebox.showerror("Firefox در دسترس نیست", self.browser.last_error, parent=self.root)

    def _save_firefox_profile(self):
        name = self.profile_choice.get().strip()
        if not name:
            messagebox.showwarning("نمایه انتخاب نشده", "ابتدا یک نمایه از فهرست انتخاب کنید.", parent=self.root)
            return
        if not self.browser.set_profile(name):
            messagebox.showerror("نمایه معتبر نیست", self.browser.last_error, parent=self.root)
            return
        self.store.set_setting("firefox_profile_name", name)
        self.profile_status.configure(
            text=f"نمایه «{name}» برای ویترین ثبت شد.\nمسیر: {self.browser.profile_dir}\n"
                 "از این پس دکمه‌های ایتا و سرویس هوش مصنوعی از همین نمایه استفاده می‌کنند."
        )
    def _workflow_tab(self):
        top = ttk.Frame(self.workflow_tab)
        top.pack(fill="x", pady=(0, 12))
        ttk.Label(top, text="مسیر تحقق هدف ویترین", style="Title.TLabel").pack(side="right")
        self.workflow_summary = ttk.Label(top, text="", style="Muted.TLabel")
        self.workflow_summary.pack(side="left")
        self.stage_tree = ttk.Treeview(
            self.workflow_tab, columns=("status", "dependencies", "output"),
            show="tree headings", height=15
        )
        self.stage_tree.heading("#0", text="مرحله")
        self.stage_tree.heading("status", text="وضعیت")
        self.stage_tree.heading("dependencies", text="پیش‌نیازها")
        self.stage_tree.heading("output", text="خروجی مورد انتظار")
        self.stage_tree.column("#0", width=230, anchor="e")
        self.stage_tree.column("status", width=150, anchor="center")
        self.stage_tree.column("dependencies", width=120, anchor="center")
        self.stage_tree.column("output", width=470, anchor="e")
        self.stage_tree.pack(fill="both", expand=True)
        self.stage_tree.bind("<<TreeviewSelect>>", self.show_stage_detail)
        self.stage_detail = tk.Text(
            self.workflow_tab, height=6, wrap="word", bg=PANEL, fg=TEXT,
            insertbackground=TEXT, selectbackground="#BFDBFE",
            relief="solid", bd=1, highlightthickness=1, highlightbackground=BORDER,
            padx=10, pady=8, font=("Segoe UI", 9), state="disabled"
        )
        self.stage_detail.pack(fill="x", pady=(8, 4))
        controls = ttk.Frame(self.workflow_tab)
        controls.pack(fill="x", pady=10)
        ttk.Button(controls, text="شروع مرحله", command=self.start_stage,
                   style="Accent.TButton").pack(side="right", padx=4)
        ttk.Button(controls, text="ثبت تکمیل با شواهد", command=self.complete_stage).pack(side="right", padx=4)
        ttk.Button(controls, text="نیازمند تصمیم مالک", command=self.escalate_stage).pack(side="right", padx=4)
        ttk.Button(controls, text="بازگشایی برای بازنگری", command=self.reopen_stage_dialog).pack(side="right", padx=4)
        ttk.Label(self.workflow_tab,
                  text="این بخش فعلاً وضعیت، وابستگی و ثبت شواهد مراحل را مدیریت می‌کند؛ اجرای خودکار وظایف تخصصی و ارزیابی معنایی شواهد هنوز پیاده‌سازی نشده است.",
                  style="Muted.TLabel").pack(anchor="e", pady=4)


    def show_stage_detail(self, _event=None):
        selected = self.stage_tree.selection()
        if not selected or not hasattr(self, "stage_detail"):
            return
        stage_id = selected[0]
        item = next((row for row in self.workflow.list_stages()
                     if row["stage_id"] == stage_id), None)
        if item is None:
            return
        lines = [
            f'گام متخصص: {item.get("workflow_id", "—")} | مرحله کسب‌وکار: {item.get("business_stage_id", "—")} | نسخه: {item.get("revision", 1)}',
            f'عنوان متخصص: {item.get("specialist_title", item["title"])}',
            f'معیار پذیرش: {item.get("acceptance", "در سند مرجع تعریف شده است.")}',
            f'گیت تصمیم: {item.get("decision", "—")}',
            f'نقطه تصمیم مالک: {item.get("owner_gate", "—")}',
            "توجه: ثبت متن شواهد به‌تنهایی اعتبار یا کفایت آن را اثبات نمی‌کند."
        ]
        self.stage_detail.configure(state="normal")
        self.stage_detail.delete("1.0", "end")
        self.stage_detail.insert("1.0", "\n".join(lines))
        self.stage_detail.configure(state="disabled")

    def _selected_stage(self):
        selected = self.stage_tree.selection()
        if not selected:
            messagebox.showinfo("انتخاب مرحله", "ابتدا یک مرحله را انتخاب کن.", parent=self.root)
            return None
        return selected[0]

    def start_stage(self):
        stage_id = self._selected_stage()
        if not stage_id:
            return
        try:
            self.workflow.transition(stage_id, "running", reason="شروع از رابط ویترین")
        except WorkflowError as exc:
            messagebox.showwarning("امکان شروع نیست", str(exc), parent=self.root)
        self.refresh_workflow()

    def complete_stage(self):
        stage_id = self._selected_stage()
        if not stage_id:
            return
        evidence = simpledialog.askstring(
            "شواهد تکمیل مرحله",
            "شناسه یا توضیح شواهدی را وارد کن که معیار پذیرش این مرحله را اثبات می‌کند:",
            parent=self.root
        )
        if not evidence or not evidence.strip():
            return
        try:
            self.workflow.transition(stage_id, "completed", evidence=evidence,
                                     reason="ثبت تکمیل از رابط ویترین")
        except WorkflowError as exc:
            messagebox.showwarning("تکمیل ثبت نشد", str(exc), parent=self.root)
        self.refresh_workflow()

    def reopen_stage_dialog(self):
        stage_id = self._selected_stage()
        if not stage_id:
            return
        reason = simpledialog.askstring(
            "بازگشایی مرحله",
            "دلیل بازنگری چیست؟ مراحل وابسته‌ای که قبلاً اجرا یا تکمیل شده‌اند نیز برای جلوگیری از استفاده از خروجی قدیمی بازنشانی می‌شوند.",
            parent=self.root
        )
        if not reason or not reason.strip():
            return
        if not messagebox.askyesno(
            "تأیید بازنگری",
            "بازنگری نسخه جدید آغاز شود؟ شواهد نسخه قبلی در تاریخچه باقی می‌ماند، اما وضعیت مراحل وابسته بازنشانی می‌شود.",
            parent=self.root
        ):
            return
        try:
            self.workflow.reopen_stage(stage_id, reason=reason)
        except WorkflowError as exc:
            messagebox.showwarning("بازگشایی انجام نشد", str(exc), parent=self.root)
        self.refresh_workflow()

    def escalate_stage(self):
        stage_id = self._selected_stage()
        if not stage_id:
            return
        reason = simpledialog.askstring("نیازمند تصمیم مالک", "چه تصمیمی لازم است؟", parent=self.root)
        if not reason:
            return
        try:
            self.workflow.transition(stage_id, "needs_owner_decision", reason=reason)
        except WorkflowError as exc:
            messagebox.showwarning("ثبت نشد", str(exc), parent=self.root)
        self.refresh_workflow()

    def refresh_workflow(self):
        if not hasattr(self, "stage_tree"):
            return
        for item in self.stage_tree.get_children():
            self.stage_tree.delete(item)
        status_labels = {
            "not_started": "شروع‌نشده", "ready": "آماده شروع",
            "running": "در حال اجرا", "blocked": "مسدود؛ پیش‌نیاز",
            "needs_owner_decision": "نیازمند تصمیم مالک",
            "qa_pending": "در انتظار کنترل کیفیت", "completed": "تکمیل‌شده",
            "failed": "ناموفق", "superseded": "جایگزین‌شده",
        }
        rows = self.workflow.list_stages()
        for item in rows:
            self.stage_tree.insert(
                "", "end", iid=item["stage_id"],
                text=f'{item["stage_id"]} | {item.get("workflow_id", "")} | {item["title"]}',
                values=(status_labels.get(item["effective_status"], item["effective_status"]),
                        "، ".join(item["dependencies"]) or "—", item["output"])
            )
        summary = self.workflow.summary()
        self.workflow_summary.configure(
            text=f'کل مراحل: {summary["total"]} | تکمیل‌شده: {summary["completed"]} | آماده شروع: {summary["effective_ready"]}'
        )


    def _operations_tab(self):
        ttk.Label(self.operations_tab, text="داده‌ها و عملیات داخلی کسب‌وکار",
                  style="Title.TLabel").pack(anchor="e", pady=(0, 5))
        ttk.Label(
            self.operations_tab,
            text="ثبت داخلی شواهد بازار، بخش مشتری، خدمت، سرنخ و پیش‌نویس محتوا؛ این بخش هیچ پیام یا انتشار بیرونی انجام نمی‌دهد.",
            style="Muted.TLabel", wraplength=1050, justify="right"
        ).pack(anchor="e", pady=(0, 10))
        self.operations_summary = ttk.Label(self.operations_tab, text="", style="Muted.TLabel")
        self.operations_summary.pack(anchor="e", pady=(0, 8))
        self.operations_tree = ttk.Treeview(
            self.operations_tab, columns=("kind", "status", "detail"),
            show="tree headings", height=13
        )
        self.operations_tree.heading("#0", text="شناسه")
        self.operations_tree.heading("kind", text="نوع رکورد")
        self.operations_tree.heading("status", text="وضعیت")
        self.operations_tree.heading("detail", text="شرح")
        self.operations_tree.column("#0", width=210, anchor="center")
        self.operations_tree.column("kind", width=160, anchor="e")
        self.operations_tree.column("status", width=150, anchor="center")
        self.operations_tree.column("detail", width=600, anchor="e")
        self.operations_tree.pack(fill="both", expand=True)
        actions = ttk.Frame(self.operations_tab)
        actions.pack(fill="x", pady=10)
        ttk.Button(actions, text="ثبت شاهد بازار", command=self.add_market_evidence_dialog,
                   style="Accent.TButton").pack(side="right", padx=4)
        ttk.Button(actions, text="ثبت بخش مشتری", command=self.add_segment_dialog).pack(side="right", padx=4)
        ttk.Button(actions, text="تعریف خدمت پیشنهادی", command=self.add_offer_dialog).pack(side="right", padx=4)
        ttk.Button(actions, text="ثبت آزمون توان", command=self.add_capability_test_dialog).pack(side="right", padx=4)
        ttk.Button(actions, text="انتخاب بخش مشتری", command=self.decide_segment_dialog).pack(side="right", padx=4)
        ttk.Button(actions, text="فعال‌سازی خدمت آزموده", command=self.approve_offer_dialog).pack(side="right", padx=4)
        ttk.Button(actions, text="ثبت سرنخ", command=self.add_lead_dialog).pack(side="right", padx=4)
        ttk.Button(actions, text="پیش‌نویس محتوا", command=self.add_content_draft_dialog).pack(side="right", padx=4)
        ttk.Button(actions, text="QA دستی محتوا", command=self.record_content_qa_dialog).pack(side="right", padx=4)
        ttk.Button(actions, text="همگام‌سازی شواهد W02", command=self.import_w02_evidence_dialog).pack(side="left", padx=4)
        ttk.Button(actions, text="به‌روزرسانی", command=self.refresh_operations).pack(side="left", padx=4)
        actions2 = ttk.Frame(self.operations_tab)
        actions2.pack(fill="x", pady=(0, 6))
        ttk.Button(actions2, text="ثبت سفارش", command=self.register_order_dialog).pack(side="right", padx=4)
        ttk.Button(actions2, text="ارزیابی سفارش", command=self.assess_order_dialog).pack(side="right", padx=4)
        ttk.Button(actions2, text="پیش‌نویس پیشنهاد", command=self.create_proposal_dialog).pack(side="right", padx=4)
        ttk.Button(actions2, text="آماده‌سازی پیشنهاد", command=self.ready_proposal_dialog).pack(side="right", padx=4)
        ttk.Button(actions2, text="ثبت پذیرش مشتری", command=self.record_acceptance_dialog).pack(side="right", padx=4)
        actions3 = ttk.Frame(self.operations_tab)
        actions3.pack(fill="x", pady=(0, 10))
        ttk.Button(actions3, text="ایجاد پروژه", command=self.create_project_dialog).pack(side="right", padx=4)
        ttk.Button(actions3, text="افزودن وظیفه", command=self.add_project_task_dialog).pack(side="right", padx=4)
        ttk.Button(actions3, text="تکمیل وظیفه", command=self.complete_project_task_dialog).pack(side="right", padx=4)
        ttk.Button(actions3, text="ثبت QA پروژه", command=self.qa_project_dialog).pack(side="right", padx=4)
        ttk.Button(actions3, text="ثبت KPI", command=self.record_kpi_dialog).pack(side="right", padx=4)
        ttk.Label(
            self.operations_tab,
            text="محدودیت ایمنی: تعریف خدمت به معنی تأیید توان نیست. هر خدمت تا قبولی آزمون سناریوهای عادی، ناقص و مرزی قابل عرضه محسوب نمی‌شود.",
            style="Muted.TLabel", wraplength=1050, justify="right"
        ).pack(anchor="e")
        self.refresh_operations()


    def import_w02_evidence_dialog(self):
        source = self.w02_evidence_path
        if not source.is_file():
            selected = filedialog.askopenfilename(
                title="انتخاب فایل شواهد W02",
                filetypes=[("CSV", "*.csv"), ("All files", "*.*")],
                parent=self.root,
            )
            if not selected:
                return
            source = Path(selected)
        try:
            count = self.operations.import_market_evidence_csv(
                source, version="0.3", force=True
            )
            messagebox.showinfo(
                "همگام‌سازی W02",
                f"{count} رکورد شواهد W02 وارد/به‌روزرسانی شد؛ شناسه‌های تکراری رکورد جدید نمی‌سازند.",
                parent=self.root,
            )
            self.refresh_operations()
        except (OperationsError, OSError) as exc:
            messagebox.showerror("همگام‌سازی W02", str(exc), parent=self.root)

    def refresh_business_summary(self):
        if not hasattr(self, "business_summary"):
            return
        counts = self.operations.counts()
        ready_offers = self.operations.db.execute(
            "SELECT COUNT(*) FROM service_offers "
            "WHERE status='ready' AND capability_status='passed' AND owner_approved=1"
        ).fetchone()[0]
        blocked_tasks = self.operations.db.execute(
            "SELECT COUNT(*) FROM project_tasks WHERE status='blocked'"
        ).fetchone()[0]
        self.business_summary.configure(
            text=(
                f'شواهد بازار: {counts["market_evidence"]} | بخش مشتری: {counts["customer_segments"]} | '
                f'خدمات آماده و تأییدشده مالک: {ready_offers} از {counts["service_offers"]} | '
                f'سرنخ: {counts["leads"]} | سفارش: {counts["orders"]} | پیشنهاد: {counts["proposals"]} | '
                f'پروژه: {counts["projects"]} | وظایف پروژه: {counts["project_tasks"]} (مسدود: {blocked_tasks}) | '
                f'QA پروژه: {counts["qa_reports"]} | پیش‌نویس محتوا: {counts["content_drafts"]} | '
                f'بازبینی QA محتوا: {counts["content_qa_reviews"]} | KPI: {counts["kpi_snapshots"]}'
            )
        )

    def refresh_operations(self):
        if not hasattr(self, "operations_tree"):
            return
        counts = self.operations.counts()
        self.operations_summary.configure(
            text=(f'شواهد بازار: {counts["market_evidence"]} | بخش مشتری: {counts["customer_segments"]} | '
                  f'خدمت: {counts["service_offers"]} | سرنخ: {counts["leads"]} | '
                  f'سفارش: {counts["orders"]} | پیشنهاد: {counts["proposals"]} | '
                  f'پروژه: {counts["projects"]} | وظیفه: {counts["project_tasks"]} | '
                  f'QA پروژه: {counts["qa_reports"]} | پیش‌نویس محتوا: {counts["content_drafts"]} | '
                  f'بازبینی QA محتوا: {counts["content_qa_reviews"]}')
        )
        for item in self.operations_tree.get_children():
            self.operations_tree.delete(item)
        specs = [
            ("market_evidence", "شاهد بازار", "problem", "confidence"),
            ("customer_segments", "بخش مشتری", "name", "status"),
            ("service_offers", "خدمت پیشنهادی", "title", "capability_status"),
            ("capability_tests", "آزمون توان", "scenario", "outcome"),
            ("leads", "سرنخ", "need_summary", "status"),
            ("orders", "سفارش", "request_summary", "status"),
            ("proposals", "پیشنهاد", "scope", "status"),
            ("projects", "پروژه", "title", "status"),
            ("project_tasks", "وظیفه پروژه", "title", "status"),
            ("qa_reports", "گزارش QA", "version", "result"),
            ("content_drafts", "پیش‌نویس محتوا", "title", "qa_status"),
            ("content_qa_reviews", "بازبینی QA محتوا", "notes", "result"),
            ("kpi_snapshots", "گزارش KPI", "period_start", "period_end"),
        ]
        rows = []
        for table, label, detail_key, status_key in specs:
            for record in self.operations.list_records(table)[:10]:
                status = record.get(status_key, "")
                if status_key == "confidence":
                    status = f'اطمینان {status:.0%}'
                elif status_key == "period_end":
                    status = f'تا {status}'
                if table == "service_offers":
                    status = f'{status} | مالک: {"بله" if record.get("owner_approved") else "خیر"}'
                rows.append((record["id"], label, str(status), str(record.get(detail_key, ""))))
        for record_id, kind, status, detail in rows[:100]:
            self.operations_tree.insert("", "end", iid=record_id,
                                        text=record_id[:12],
                                        values=(kind, status, detail[:240]))
        self.refresh_business_summary()

    def _choose_operation_record(self, table: str, title: str, label: str):
        records = self.operations.list_records(table)
        if not records:
            messagebox.showinfo(title, "ابتدا یک رکورد از این نوع ثبت کن.", parent=self.root)
            return None
        lines = []
        for item in records[:30]:
            name = item.get("name") or item.get("title") or item.get("id")
            status = item.get("status") or item.get("capability_status") or ""
            lines.append(f'{item["id"][:12]} | {name} | {status}')
        choice = simpledialog.askstring(
            title, label + "\n" + "\n".join(lines) + "\nکد ابتدای شناسه را وارد کن:",
            parent=self.root
        )
        if not choice:
            return None
        matches = [item for item in records if item["id"].startswith(choice.strip())]
        if len(matches) != 1:
            messagebox.showwarning("شناسه نامشخص", "شناسه باید دقیقاً به یک رکورد اشاره کند.", parent=self.root)
            return None
        return matches[0]["id"]

    def decide_segment_dialog(self):
        segment_id = self._choose_operation_record(
            "customer_segments", "انتخاب بخش مشتری", "بخش موردنظر برای انتخاب نهایی:"
        )
        if not segment_id:
            return
        if not messagebox.askyesno(
            "تصمیم مالک", "این بخش مشتری به‌عنوان بخش آغازین انتخاب شود؟",
            parent=self.root
        ):
            return
        try:
            self.operations.decide_segment(
                segment_id, decision="selected", owner_confirmed=True,
                note="انتخاب صریح مالک از رابط ویترین",
            )
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("انتخاب بخش مشتری", str(exc), parent=self.root)

    def add_capability_test_dialog(self):
        offer_id = self._choose_operation_record(
            "service_offers", "آزمون توان خدمت", "شناسه خدمت پیشنهادی:"
        )
        if not offer_id:
            return
        scenario = simpledialog.askstring(
            "سناریوی آزمون", "یکی از این موارد را وارد کن: normal / incomplete / edge / custom",
            parent=self.root
        )
        expected = simpledialog.askstring("معیار", "نتیجه مورد انتظار:", parent=self.root)
        actual = simpledialog.askstring("نتیجه واقعی", "نتیجه مشاهده‌شده:", parent=self.root)
        outcome = simpledialog.askstring("نتیجه آزمون", "یکی از این موارد: pass / fail / blocked", parent=self.root)
        evidence = simpledialog.askstring("شواهد آزمون", "مسیر یا شناسه گزارش/فایل آزمون:", parent=self.root)
        if not all((scenario, expected, actual, outcome, evidence)):
            return
        independent = messagebox.askyesno(
            "بازبینی مستقل", "آیا این نتیجه توسط ارزیاب مستقل از AI بررسی شده است؟",
            parent=self.root
        )
        try:
            self.operations.add_capability_test(
                offer_id=offer_id, scenario=scenario.strip(),
                expected_result=expected, actual_result=actual,
                outcome=outcome.strip(), evidence_ref=evidence,
                independent_review=independent,
            )
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("ثبت آزمون توان", str(exc), parent=self.root)

    def approve_offer_dialog(self):
        offer_id = self._choose_operation_record(
            "service_offers", "فعال‌سازی خدمت", "شناسه خدمت (باید همه سناریوهای لازم را گذرانده باشد):"
        )
        if not offer_id:
            return
        if not messagebox.askyesno(
            "تصمیم مالک",
            "آزمون توان به‌تنهایی کافی نیست. آیا فعال‌سازی داخلی این خدمت را تأیید می‌کنی؟",
            parent=self.root
        ):
            return
        try:
            self.operations.approve_offer(offer_id, owner_confirmed=True)
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("فعال‌سازی خدمت", str(exc), parent=self.root)

    def add_market_evidence_dialog(self):
        problem = simpledialog.askstring("شاهد بازار", "مسئله بازار چیست؟", parent=self.root)
        if not problem:
            return
        claim = simpledialog.askstring("شاهد بازار", "این منبع چه ادعایی را پشتیبانی می‌کند؟", parent=self.root)
        url = simpledialog.askstring("منبع", "نشانی عمومی HTTP/HTTPS منبع:", parent=self.root)
        observed = simpledialog.askstring("تاریخ مشاهده", "تاریخ مشاهده (YYYY-MM-DD):", parent=self.root)
        confidence = simpledialog.askstring("اطمینان", "سطح اطمینان از 0 تا 1 (مثلاً 0.7):", parent=self.root)
        if not all((claim, url, observed, confidence)):
            return
        try:
            self.operations.add_market_evidence(
                problem=problem, claim=claim, source_url=url,
                observed_at=observed, confidence=float(confidence),
            )
            self.refresh_operations()
        except (ValueError, OperationsError) as exc:
            messagebox.showerror("ثبت شاهد بازار", str(exc), parent=self.root)

    def add_segment_dialog(self):
        name = simpledialog.askstring("بخش مشتری", "نام بخش مشتری:", parent=self.root)
        if not name:
            return
        problem = simpledialog.askstring("مسئله مشتری", "مسئله اصلی این بخش:", parent=self.root)
        if not problem:
            return
        try:
            self.operations.create_segment(name=name, problem=problem)
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("ثبت بخش مشتری", str(exc), parent=self.root)

    def add_offer_dialog(self):
        title = simpledialog.askstring("خدمت پیشنهادی", "عنوان خدمت:", parent=self.root)
        if not title:
            return
        outcome = simpledialog.askstring("نتیجه مشتری", "نتیجه مورد انتظار برای مشتری:", parent=self.root)
        scope = simpledialog.askstring("دامنه خدمت", "دامنه محدود و قابل آزمون:", parent=self.root)
        if not outcome or not scope:
            return
        segments = self.operations.list_records("customer_segments")
        segment_id = None
        if segments:
            segment_id = self._choose_operation_record(
                "customer_segments", "اتصال خدمت به بخش مشتری",
                "بخش مشتری هدف (اختیاری، برای اتصال این خدمت):"
            )
        try:
            self.operations.create_offer(
                title=title, customer_outcome=outcome, scope=scope,
                segment_id=segment_id,
            )
            self.refresh_operations()
            messagebox.showinfo(
                "خدمت ثبت شد",
                "این فقط یک گزینه پیشنهادی است؛ تا ثبت و قبولی آزمون‌های توان، وضعیت قابل عرضه ندارد.",
                parent=self.root,
            )
        except OperationsError as exc:
            messagebox.showerror("ثبت خدمت", str(exc), parent=self.root)

    def add_lead_dialog(self):
        source = simpledialog.askstring("سرنخ", "منبع سرنخ:", parent=self.root)
        if not source:
            return
        need = simpledialog.askstring("نیاز مشتری", "خلاصه نیاز (بدون اطلاعات حساس):", parent=self.root)
        if not need:
            return
        label = simpledialog.askstring("شناسه مشتری", "برچسب مستعار مشتری (اختیاری؛ بدون شماره/اطلاعات شخصی):", parent=self.root) or ""
        try:
            self.operations.create_lead(source=source, need_summary=need, customer_label=label)
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("ثبت سرنخ", str(exc), parent=self.root)


    def register_order_dialog(self):
        lead_id = self._choose_operation_record("leads", "ثبت سفارش", "شناسه سرنخ:")
        if not lead_id:
            return
        offer_id = self._choose_operation_record("service_offers", "خدمت سفارش", "شناسه خدمت:")
        if not offer_id:
            return
        request = simpledialog.askstring("شرح سفارش", "نیاز و دامنه درخواستی مشتری:", parent=self.root)
        if not request:
            return
        try:
            self.operations.create_order(
                lead_id=lead_id, offer_id=offer_id, request_summary=request
            )
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("ثبت سفارش", str(exc), parent=self.root)

    def assess_order_dialog(self):
        order_id = self._choose_operation_record("orders", "ارزیابی سفارش", "شناسه سفارش:")
        if not order_id:
            return
        qualified = messagebox.askyesno(
            "نتیجه ارزیابی",
            "آیا سفارش در دامنه خدمت آزموده و فعال‌شده قرار دارد و قابل انجام است؟\n"
            "انتخاب «خیر» سفارش را رد می‌کند.",
            parent=self.root,
        )
        reason = simpledialog.askstring("دلیل ارزیابی", "دلیل تصمیم و محدودیت‌های مهم:", parent=self.root)
        if not reason:
            return
        try:
            self.operations.assess_order(
                order_id, decision="qualified" if qualified else "declined",
                reason=reason,
            )
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("ارزیابی سفارش", str(exc), parent=self.root)

    def create_proposal_dialog(self):
        order_id = self._choose_operation_record(
            "orders", "پیش‌نویس پیشنهاد", "شناسه سفارش (باید qualified باشد):"
        )
        if not order_id:
            return
        amount = simpledialog.askstring("مبلغ پیشنهاد", "مبلغ در کوچک‌ترین واحد ارز (عدد صحیح):", parent=self.root)
        currency = simpledialog.askstring("واحد پول", "واحد پول (مثلاً IRR یا IRT):", parent=self.root)
        scope = simpledialog.askstring("دامنه", "دامنه دقیق پیشنهاد:", parent=self.root)
        delivery = simpledialog.askstring("زمان تحویل", "زمان تحویل/برنامه:", parent=self.root)
        assumptions = simpledialog.askstring("فرض‌ها", "فرض‌ها و موارد خارج از دامنه (اختیاری):", parent=self.root) or ""
        if not all((amount, currency, scope, delivery)):
            return
        try:
            self.operations.create_proposal(
                order_id=order_id, amount_minor=int(amount), currency=currency,
                scope=scope, delivery_window=delivery, assumptions=assumptions,
            )
            self.refresh_operations()
        except (ValueError, OperationsError) as exc:
            messagebox.showerror("پیش‌نویس پیشنهاد", str(exc), parent=self.root)

    def ready_proposal_dialog(self):
        proposal_id = self._choose_operation_record("proposals", "آماده‌سازی پیشنهاد", "شناسه پیش‌نویس:")
        if not proposal_id:
            return
        if not messagebox.askyesno(
            "آماده‌سازی داخلی",
            "پیشنهاد به وضعیت آماده داخلی منتقل شود؟ این کار هیچ پیام یا پیشنهاد بیرونی ارسال نمی‌کند.",
            parent=self.root,
        ):
            return
        try:
            self.operations.set_proposal_ready(proposal_id)
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("آماده‌سازی پیشنهاد", str(exc), parent=self.root)

    def record_acceptance_dialog(self):
        order_id = self._choose_operation_record(
            "orders", "ثبت پذیرش مشتری", "شناسه سفارش با پیشنهاد آماده:"
        )
        if not order_id:
            return
        if not messagebox.askyesno(
            "مدرک پذیرش",
            "آیا واقعاً پاسخ/پذیرش مشتری را دریافت کرده‌ای؟ این بخش فقط ثبت مدرک ورودی است و هیچ پیامی ارسال نمی‌کند.",
            parent=self.root,
        ):
            return
        evidence = simpledialog.askstring(
            "مرجع پذیرش", "شناسه یا مسیر مدرک پذیرش مشتری (بدون درج اطلاعات حساس):",
            parent=self.root,
        )
        if not evidence:
            return
        try:
            self.operations.record_customer_acceptance(order_id, evidence)
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("ثبت پذیرش", str(exc), parent=self.root)

    def create_project_dialog(self):
        order_id = self._choose_operation_record(
            "orders", "ایجاد پروژه", "شناسه سفارش با پذیرش ثبت‌شده:"
        )
        if not order_id:
            return
        title = simpledialog.askstring("عنوان پروژه", "عنوان پروژه:", parent=self.root)
        scope = simpledialog.askstring("دامنه پروژه", "دامنه مصوب پروژه:", parent=self.root)
        if not title or not scope:
            return
        try:
            self.operations.create_project(order_id=order_id, title=title, scope=scope)
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("ایجاد پروژه", str(exc), parent=self.root)

    def add_project_task_dialog(self):
        project_id = self._choose_operation_record("projects", "وظیفه پروژه", "شناسه پروژه:")
        if not project_id:
            return
        title = simpledialog.askstring("عنوان وظیفه", "عنوان وظیفه:", parent=self.root)
        details = simpledialog.askstring("جزئیات وظیفه", "شرح/معیار تکمیل:", parent=self.root) or ""
        if not title:
            return
        try:
            self.operations.add_project_task(project_id=project_id, title=title, details=details)
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("افزودن وظیفه", str(exc), parent=self.root)

    def complete_project_task_dialog(self):
        task_id = self._choose_operation_record("project_tasks", "تکمیل وظیفه", "شناسه وظیفه:")
        if not task_id:
            return
        output_ref = simpledialog.askstring(
            "مرجع خروجی", "مسیر فایل یا شناسه خروجی تولیدشده:", parent=self.root
        )
        if not output_ref:
            return
        try:
            self.operations.update_project_task(task_id, status="done", output_ref=output_ref)
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("تکمیل وظیفه", str(exc), parent=self.root)

    def qa_project_dialog(self):
        project_id = self._choose_operation_record("projects", "QA پروژه", "شناسه پروژه:")
        if not project_id:
            return
        version = simpledialog.askstring("نسخه خروجی", "شناسه نسخه/تحویل:", parent=self.root)
        if not version:
            return
        criteria = []
        for index in range(1, 4):
            name = simpledialog.askstring(
                "معیار QA", f"معیار شماره {index} (برای پایان خالی بگذار):", parent=self.root
            )
            if not name:
                break
            result = simpledialog.askstring(
                "نتیجه معیار", "یکی از این موارد: pass / fail / blocked", parent=self.root
            )
            if not result:
                return
            criteria.append({"criterion": name, "result": result.strip().lower()})
        if not criteria:
            return
        overall = "pass" if all(item["result"] == "pass" for item in criteria) else "fail"
        notes = simpledialog.askstring("یادداشت QA", "نقص‌ها یا توضیحات (اختیاری):", parent=self.root) or ""
        try:
            self.operations.record_qa(
                project_id=project_id, version=version, criteria=criteria,
                result=overall, notes=notes,
            )
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("QA پروژه", str(exc), parent=self.root)

    def record_kpi_dialog(self):
        start = simpledialog.askstring("بازه KPI", "شروع بازه (YYYY-MM-DD):", parent=self.root)
        end = simpledialog.askstring("بازه KPI", "پایان بازه (YYYY-MM-DD):", parent=self.root)
        if not start or not end:
            return
        fields = [
            ("audience", "مخاطب/بازدید"),
            ("leads", "سرنخ"),
            ("qualified_leads", "سرنخ واجد شرایط"),
            ("orders", "سفارش"),
            ("revenue_minor", "درآمد در کوچک‌ترین واحد پول"),
            ("cost_minor", "هزینه در کوچک‌ترین واحد پول"),
            ("deliveries", "تحویل"),
            ("accepted_deliveries", "تحویل پذیرفته‌شده"),
        ]
        values = {}
        try:
            for key, label in fields:
                raw = simpledialog.askstring("ثبت KPI", f"{label} (عدد؛ خالی=صفر):", parent=self.root) or "0"
                values[key] = int(raw)
            notes = simpledialog.askstring("یادداشت KPI", "یادداشت/واحد پول:", parent=self.root) or ""
            self.operations.record_kpi(
                period_start=start, period_end=end, notes=notes, **values
            )
            self.refresh_operations()
        except (ValueError, OperationsError) as exc:
            messagebox.showerror("ثبت KPI", str(exc), parent=self.root)

    def record_content_qa_dialog(self):
        content_id = self._choose_operation_record(
            "content_drafts", "بازبینی QA محتوا", "شناسه پیش‌نویس:"
        )
        if not content_id:
            return
        criteria = CONTENT_QA_QUESTIONS
        checks = {}
        for key, question in criteria:
            checks[key] = messagebox.askyesno(
                "چک‌لیست QA محتوا", question + "\n\n«خیر» این پیش‌نویس را مسدود می‌کند.",
                parent=self.root,
            )
        notes = simpledialog.askstring(
            "یادداشت QA محتوا", "نقص‌ها یا توضیحات بازبینی (اختیاری):",
            parent=self.root,
        ) or ""
        try:
            review_id = self.operations.record_content_qa(
                content_id, checks, notes=notes
            )
            result = "passed" if all(checks.values()) else "blocked"
            if result == "passed":
                messagebox.showinfo(
                    "QA محتوا گذرانده شد",
                    f"همه معیارها تأیید شدند. شناسه بازبینی: {review_id[:12]}",
                    parent=self.root,
                )
            else:
                messagebox.showwarning(
                    "پیش‌نویس مسدود شد",
                    "حداقل یک معیار QA تأیید نشد. انتشار یا ارسال بیرونی همچنان غیرفعال است.",
                    parent=self.root,
                )
            self.refresh_operations()
        except OperationsError as exc:
            messagebox.showerror("ثبت QA محتوا", str(exc), parent=self.root)

    def add_content_draft_dialog(self):
        window = tk.Toplevel(self.root)
        window.title("پیش‌نویس محتوای ویترین")
        window.geometry("720x560")
        window.configure(bg=BG)
        ttk.Label(window, text="عنوان محتوا").pack(anchor="e", padx=12, pady=(12, 4))
        title_var = tk.StringVar()
        ttk.Entry(window, textvariable=title_var, justify="right").pack(fill="x", padx=12)
        ttk.Label(window, text="متن پیش‌نویس").pack(anchor="e", padx=12, pady=(10, 4))
        body = tk.Text(window, height=16, wrap="word", bg=PANEL, fg=TEXT,
                       insertbackground=TEXT, font=("Segoe UI", 10))
        body.pack(fill="both", expand=True, padx=12)
        ttk.Label(window, text="منابع (هر نشانی در یک خط)").pack(anchor="e", padx=12, pady=(10, 4))
        sources = tk.Text(window, height=4, wrap="word", bg=PANEL, fg=TEXT,
                          insertbackground=TEXT, font=("Segoe UI", 9))
        sources.pack(fill="x", padx=12)
        def save_draft():
            try:
                self.operations.create_content_draft(
                    title=title_var.get(), body=body.get("1.0", "end").strip(),
                    sources=[x.strip() for x in sources.get("1.0", "end").splitlines() if x.strip()],
                )
                window.destroy()
                self.refresh_operations()
            except OperationsError as exc:
                messagebox.showerror("ذخیره پیش‌نویس", str(exc), parent=window)
        ttk.Button(window, text="ذخیره پیش‌نویس داخلی", command=save_draft,
                   style="Accent.TButton").pack(pady=12)

    def refresh_backup_status(self):
        enabled = self.backup_scheduler.enabled
        interval = self.backup_scheduler.interval_hours
        last = self.backup_scheduler.last_backup_at
        if last:
            try:
                last_text = datetime.fromisoformat(last).astimezone().strftime("%Y-%m-%d %H:%M")
            except ValueError:
                last_text = "نامشخص"
        else:
            last_text = "هنوز ثبت نشده"
        state = "فعال" if enabled else "غیرفعال"
        self.backup_status.configure(
            text=f"پشتیبان‌گیری زمان‌بندی‌شده: {state} | هر {interval} ساعت هنگام بازبودن برنامه | آخرین نسخه: {last_text}"
        )

    def toggle_scheduled_backup(self):
        self.backup_scheduler.set_enabled(not self.backup_scheduler.enabled)
        self.refresh_backup_status()

    def set_backup_interval_dialog(self):
        hours = simpledialog.askinteger(
            "فاصله پشتیبان‌گیری",
            "فاصله بین نسخه‌های خودکار (۱ تا ۷۲۰ ساعت):",
            initialvalue=self.backup_scheduler.interval_hours,
            minvalue=1, maxvalue=720, parent=self.root,
        )
        if hours is None:
            return
        try:
            self.backup_scheduler.set_interval_hours(hours)
            self.refresh_backup_status()
        except ValueError as exc:
            messagebox.showerror("تنظیم پشتیبان‌گیری", str(exc), parent=self.root)

    def _scheduled_backup_tick(self):
        try:
            path = self.backup_scheduler.run_if_due()
            if path:
                self.refresh_backup_status()
        except Exception as exc:
            if not self._backup_error_shown:
                self._backup_error_shown = True
                messagebox.showwarning(
                    "پشتیبان‌گیری زمان‌بندی‌شده",
                    f"ساخت نسخه پشتیبان خودکار ناموفق بود: {exc}",
                    parent=self.root,
                )
        finally:
            if self.root.winfo_exists():
                self.root.after(60 * 60 * 1000, self._scheduled_backup_tick)

    def backup_now(self):
        try:
            path = self.store.backup_snapshot(app_data_dir() / "backups")
            self.backup_scheduler.mark_completed(path)
            self.refresh_backup_status()
            messagebox.showinfo("پشتیبان‌گیری", f"نسخه پشتیبان سالم ساخته شد.\n{path.name}", parent=self.root)
        except Exception as exc:
            messagebox.showerror("خطای پشتیبان‌گیری", str(exc), parent=self.root)

    def restore_backup(self):
        source = filedialog.askopenfilename(
            parent=self.root,
            title="انتخاب نسخه پشتیبان ویترین",
            initialdir=str(app_data_dir() / "backups"),
            filetypes=[("SQLite backup", "*.sqlite3"), ("All files", "*.*")],
        )
        if not source:
            return
        if not messagebox.askyesno(
            "تأیید بازیابی",
            "بازیابی، اطلاعات فعلی را با محتوای نسخه انتخاب‌شده جایگزین می‌کند. "
            "ابتدا از وضعیت فعلی یک نسخه پشتیبان ساخته می‌شود. ادامه می‌دهید؟",
            parent=self.root,
        ):
            return
        try:
            safety = self.store.backup_snapshot(app_data_dir() / "backups")
            self.store.restore_snapshot(Path(source))
            self.backup_scheduler.mark_completed(safety)
            self._notified_pending.clear()
            self.refresh()
            messagebox.showinfo("بازیابی انجام شد",
                                f"اطلاعات بازیابی شد. نسخه قبل از بازیابی محفوظ است: {safety.name}",
                                parent=self.root)
        except Exception as exc:
            messagebox.showerror("بازیابی ناموفق", str(exc), parent=self.root)
    def _poll_pending_approvals(self):
        try:
            if self._active_approval_popup is None or not self._active_approval_popup.winfo_exists():
                self._active_approval_popup = None
                pending = self.store.list_approvals("pending")
                next_item = next((x for x in pending if x["id"] not in self._notified_pending), None)
                if next_item:
                    self._notified_pending.add(next_item["id"])
                    self._show_approval_popup(next_item)
        finally:
            if self.root.winfo_exists():
                self.root.after(1000, self._poll_pending_approvals)

    def show_selected_approval(self):
        approval_id = self._selected_approval()
        if not approval_id:
            return
        item = next((x for x in self.store.list_approvals() if x["id"] == approval_id), None)
        if item is None:
            return
        if item["status"] != "pending":
            messagebox.showinfo("درخواست فعال نیست", "فقط درخواست‌های در انتظار قابل تصمیم‌گیری‌اند.", parent=self.root)
            return
        self._show_approval_popup(item)

    def _open_verified_media_preview(self, asset: dict, parent) -> bool:
        """Open a verified non-embedded attachment in the Windows default application."""
        try:
            path, _payload, _mime_type = _verified_media_preview_payload(asset)
            opener = getattr(os, "startfile", None)
            if not callable(opener):
                raise OSError("بازکردن رسانه با برنامه پیش‌فرض فقط در نسخه ویندوز پشتیبانی می‌شود.")
            opener(str(path))
            return True
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror("بازکردن رسانه تأییدشده", str(exc), parent=parent)
            return False

    def _show_verified_media_preview(self, asset: dict, parent) -> bool:
        """Show verified still images inside Vitrin; use the OS viewer for video/PDF."""
        window = None
        try:
            path, payload, mime_type = _verified_media_preview_payload(asset)
            if mime_type not in _VERIFIED_IMAGE_FORMATS:
                opener = getattr(os, "startfile", None)
                if not callable(opener):
                    raise OSError("پیش‌نمایش ویدئو و PDF با برنامه پیش‌فرض فقط در ویندوز پشتیبانی می‌شود.")
                opener(str(path))
                return True

            image, original_size, frame_count = _decode_embedded_image_preview(payload, mime_type)
            try:
                window = tk.Toplevel(parent)
                window.title(f"پیش‌نمایش رسانه — {path.name}")
                window.geometry("1000x720")
                window.minsize(640, 480)
                window.transient(parent)
                content = ttk.Frame(window, padding=16)
                content.pack(fill="both", expand=True)
                ttk.Label(
                    content, text=path.name, style="Title.TLabel"
                ).pack(anchor="e", pady=(0, 6))
                ttk.Label(
                    content,
                    text=(
                        f"{original_size[0]:,} × {original_size[1]:,} پیکسل"
                        f"  |  {len(payload):,} بایت"
                        f"  |  SHA-256: {hashlib.sha256(payload).hexdigest()[:16]}…"
                    ),
                    style="Muted.TLabel",
                ).pack(anchor="e", pady=(0, 10))
                photo = ImageTk.PhotoImage(image, master=window)
                image_label = ttk.Label(content, image=photo)
                image_label.image = photo
                image_label.pack(fill="both", expand=True)
                note = (
                    "فریم نخست نمایش داده شده است؛ پخش انیمیشن داخل ویترین انجام نمی‌شود."
                    if frame_count > 1
                    else "این پیش‌نمایش از همان بایت‌هایی ساخته شده که هش آن‌ها با نسخه تأییدشده تطبیق داده شد."
                )
                ttk.Label(
                    content, text=note, style="Muted.TLabel", wraplength=920,
                ).pack(anchor="e", pady=(8, 0))
                ttk.Button(
                    content, text="بستن", command=window.destroy,
                ).pack(anchor="w", pady=(10, 0))
                window.protocol("WM_DELETE_WINDOW", window.destroy)
            finally:
                image.close()
            return True
        except (OSError, ValueError, TypeError, tk.TclError) as exc:
            if window is not None:
                try:
                    window.destroy()
                except tk.TclError:
                    pass
            messagebox.showerror("پیش‌نمایش رسانه تأییدشده", str(exc), parent=parent)
            return False

    def _show_approval_popup(self, item):
        if self._active_approval_popup is not None and self._active_approval_popup.winfo_exists():
            return
        window = tk.Toplevel(self.root)
        self._active_approval_popup = window
        window.title("درخواست نیازمند تصمیم مالک")
        window.geometry("760x620")
        window.minsize(600, 460)
        window.configure(bg=BG)
        window.transient(self.root)
        body = ttk.Frame(window, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="درخواست بررسی پیش‌نویس کانال", style="Title.TLabel").pack(anchor="e", pady=(0, 12))
        ttk.Label(body, text=f"مقصد دقیق: {item['destination']}", wraplength=700).pack(anchor="e", fill="x", pady=5)
        ttk.Label(body, text=f"شناسه درخواست: {item['id']}", style="Muted.TLabel").pack(anchor="e", pady=3)
        ttk.Label(body, text="متن کامل پست کانال:", style="Muted.TLabel").pack(anchor="e", pady=(12, 4))
        message_box = tk.Text(body, height=12, wrap="word", font=("Segoe UI", 10),
                              bg=PANEL, fg=TEXT, insertbackground=TEXT, selectbackground="#BFDBFE",
                              relief="flat", padx=10, pady=10)
        message_box.pack(fill="both", expand=True)
        message_box.insert("1.0", item["message"])
        message_box.configure(state="disabled")
        attachments = item.get("attachments", [])
        if attachments:
            names = "\n".join(
                f"- {a.get('name', 'فایل')} | {a.get('size', 0)} بایت | SHA-256: {a.get('sha256', '')}"
                for a in attachments
            )
        else:
            names = "بدون پیوست"
        ttk.Label(body, text=f"پیوست‌ها:\n{names}", justify="right",
                  style="Muted.TLabel", wraplength=700).pack(anchor="e", fill="x", pady=10)
        for asset in attachments:
            asset_name = str(asset.get("name") or "رسانه پیوست‌شده")
            ttk.Button(
                body, text=f"بازکردن و مشاهده: {asset_name}",
                command=lambda selected_asset=asset: self._show_verified_media_preview(
                    selected_asset, window
                ),
            ).pack(anchor="e", pady=3)
        publication_drafts = []
        approval_ready = True
        if str(item["destination"]).startswith("eitaayar:"):
            approved_hashes = sorted(
                str(asset.get("sha256") or "") for asset in attachments
            )
            for draft in self.operations.list_content_drafts():
                if (
                    draft["channel"] != "eitaa"
                    or draft["body"] != item["message"]
                    or not self.operations.content_is_ready_for_owner_approval(draft)
                ):
                    continue
                try:
                    self.operations.validate_content_disclosure(draft["id"])
                    self.operations.validate_content_claim_review(draft["id"])
                except OperationsError:
                    continue
                current_assets = self.operations.list_content_assets(draft["id"])
                if sorted(asset["sha256"] for asset in current_assets) != approved_hashes:
                    continue
                if all(self.operations.verify_content_asset(asset) for asset in current_assets):
                    publication_drafts.append(draft)
            source_urls = (
                sorted(set(publication_drafts[0].get("sources", [])))
                if len(publication_drafts) == 1 else []
            )
            if source_urls:
                ttk.Label(
                    body,
                    text="منابع ثبت‌شده برای این پیش‌نویس:\n" + "\n".join(source_urls),
                    style="Muted.TLabel", wraplength=700, justify="right",
                ).pack(anchor="e", fill="x", pady=6)
            channel = str(item["destination"]).split(":", 1)[1]
            channel_preflight_ok = False
            channel_preflight_reason = ""
            try:
                self._require_verified_eitaayar_channel(channel)
                channel_preflight_ok = True
            except EitaaYarError as exc:
                channel_preflight_reason = str(exc)
            approval_ready = (
                EitaaYarClient.OUTBOUND_PUBLICATION_ENABLED
                and len(publication_drafts) == 1
                and channel_preflight_ok
            )
            approval_note = (
                "انتشار ایتایار در این نسخه موقتاً غیرفعال است؛ هیچ پیام یا فایلی ارسال نخواهد شد و این پنجره تأیید انتشار ثبت نمی‌کند. "
                "بررسی getMe، صفحه عمومی و تأیید مالک فقط اطلاعات تشخیصی‌اند و مجوز ارسال ایجاد نمی‌کنند. "
            )
            if len(publication_drafts) == 1 and publication_drafts[0].get("claim_review_required") == 1:
                approval_note += "کنترل ساختاری شواهد و خودبازبینی مدل انجام شده، اما خودبازبینی مستقل نیست. "
            elif len(publication_drafts) == 1:
                approval_note += "چک‌لیست دستی QA این پیش‌نویس تکمیل شده است. "
            approval_note += (
                "برای جلوگیری از برداشت اشتباه، دکمه تأیید انتشار تا ارائه پیش‌آزمون امن و مستند غیرفعال می‌ماند. "
                "زمان‌بندی خودکار نیز غیرفعال است."
            )
            if not approval_ready:
                approval_note += (
                    " انتشار هنوز آماده نیست: "
                    + (
                        channel_preflight_reason
                        if channel_preflight_reason else
                        "پیش‌نویس یکتای منطبق با متن و رسانه پیدا نشد."
                    )
                )
            if item.get("attachments"):
                approval_note += (
                    " بایت‌های فایل اصلی پیش از بارگذاری با هش نمایش‌داده‌شده تطبیق داده می‌شود؛ "
                    "هر پست فقط یک رسانه و زیرنویس حداکثر ۱۰۰۰ نویسه دارد."
                )
                conversion_note = _eitaayar_media_conversion_note(item["attachments"])
                if conversion_note:
                    approval_note += " " + conversion_note
                approval_note += " " + _eitaayar_file_method_ambiguity_note()
        else:
            approval_note = "تأیید فقط برای همین مقصد، متن و هش پیوست‌ها ثبت می‌شود."
        ttk.Label(body, text=approval_note,
                  style="Muted.TLabel", wraplength=700).pack(anchor="e", fill="x", pady=5)
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=(12, 0))
        approve_button = ttk.Button(
            controls,
            text=(
                "تأیید و انتشار نهایی"
                if approval_ready else
                "انتشار ایتایار در این نسخه غیرفعال است"
                if not EitaaYarClient.OUTBOUND_PUBLICATION_ENABLED else
                "تأیید انتشار (نیازمند بررسی)"
            ),
            style="Accent.TButton",
            command=lambda: self._popup_decide(item["id"], "approved", window),
            state="normal" if approval_ready else "disabled",
        )
        approve_button.pack(side="right", padx=4)
        if str(item["destination"]).startswith("eitaayar:") and not approval_ready:
            ttk.Label(
                controls,
                text=(
                    "انتشار در این نسخه غیرفعال است؛ هیچ پیام یا فایلی ارسال نمی‌شود."
                    if not EitaaYarClient.OUTBOUND_PUBLICATION_ENABLED else
                    "ابتدا اتصال و تأیید مقصد کانال را در تنظیمات تکمیل کن."
                ),
                style="Muted.TLabel", wraplength=480, justify="right",
            ).pack(side="right", padx=8)
        ttk.Button(controls, text="رد درخواست",
                   command=lambda: self._popup_decide(item["id"], "rejected", window)).pack(side="right", padx=4)
        ttk.Button(controls, text="ویرایش",
                   command=lambda: self._popup_edit(item["id"], window)).pack(side="right", padx=4)
        ttk.Button(controls, text="بستن؛ بدون تأیید",
                   command=window.destroy).pack(side="left", padx=4)
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.lift()
        window.focus_force()

    def _popup_decide(self, approval_id, decision, window):
        item = next((x for x in self.store.list_approvals() if x["id"] == approval_id), None)
        if item is None or item["status"] != "pending":
            messagebox.showwarning("درخواست دیگر فعال نیست",
                                   "این درخواست دیگر در وضعیت انتظار نیست.", parent=window)
            window.destroy()
            self.refresh()
            return
        if decision == "approved" and str(item["destination"]).startswith("eitaayar:"):
            if not EitaaYarClient.OUTBOUND_PUBLICATION_ENABLED:
                messagebox.showwarning(
                    "انتشار ایتایار غیرفعال است",
                    "در این نسخه هیچ پیام یا فایلی ارسال نمی‌شود و هیچ تأیید انتشار ثبت نشد.",
                    parent=window,
                )
                return
            try:
                self._require_verified_eitaayar_channel(item["destination"].split(":", 1)[1])
            except EitaaYarError as exc:
                messagebox.showwarning("اتصال کانال نیازمند بررسی است", str(exc), parent=window)
                return
        # The approval window already displays the exact destination, full
        # message, and attachment hashes. Its explicit Approve/Reject button is
        # the owner's single final decision; do not add a second confirmation.
        try:
            self.store.decide_approval(approval_id, decision)
        except ValueError as exc:
            messagebox.showwarning(
                "درخواست دیگر فعال نیست",
                str(exc) or "درخواست هم‌زمان در پنجره دیگری تغییر کرده است.",
                parent=window,
            )
            window.destroy()
            self.refresh()
            return
        window.destroy()
        if decision == "approved" and str(item["destination"]).startswith("eitaayar:"):
            self._publish_approved_eitaayar(approval_id)
        elif decision == "approved":
            messagebox.showinfo(
                "تأیید ثبت شد",
                "تأیید برای همین مقصد، متن و پیوست‌ها ثبت شد؛ این درخواست به ایتایار متصل نیست.",
                parent=self.root,
            )
        self.refresh()

    def _publish_approved_eitaayar(self, approval_id: str):
        if not EitaaYarClient.OUTBOUND_PUBLICATION_ENABLED:
            messagebox.showerror(
                "انتشار ایتایار غیرفعال است",
                "در این نسخه هیچ درخواست ارسال به شبکه فرستاده نمی‌شود؛ تأیید و صف انتشار تغییر نکرد.",
                parent=self.root,
            )
            return
        if approval_id in self._publishing_approvals:
            return
        self._publishing_approvals.add(approval_id)
        item = next(
            (record for record in self.store.list_approvals() if record["id"] == approval_id),
            None,
        )
        if not item or item["status"] != "approved" or not item["destination"].startswith("eitaayar:"):
            self._publishing_approvals.discard(approval_id)
            messagebox.showerror("انتشار متوقف شد", "درخواست تأیید معتبر و فعال پیدا نشد.", parent=self.root)
            return
        channel = item["destination"].split(":", 1)[1]
        prior_attempt = self.store.db.execute(
            "SELECT 1 FROM events WHERE entity_id=? AND event_type IN "
            "('eitaayar.send_started','eitaayar.message_sent') LIMIT 1",
            (approval_id,),
        ).fetchone()
        if prior_attempt:
            self._publishing_approvals.discard(approval_id)
            messagebox.showwarning(
                "جلوگیری از ارسال تکراری",
                "برای این تأیید قبلاً درخواست ارسال آغاز شده است. حتی اگر نتیجه مبهم بوده باشد، "
                "ارسال مجدد خودکار مجاز نیست؛ ابتدا کانال را دستی بررسی کن.",
                parent=self.root,
            )
            return
        try:
            channel = self._require_verified_eitaayar_channel(channel)
            approved_assets = item.get("attachments", [])
            attachment_paths = [asset["path"] for asset in approved_assets]
            if len(attachment_paths) > 1:
                raise EitaaYarError("این نسخه برای هر پست فقط یک رسانه می‌فرستد.")
            if attachment_paths and len(item["message"]) > 1000:
                raise EitaaYarError("متن زیرنویس رسانه باید حداکثر ۱۰۰۰ نویسه باشد.")
            if not attachment_paths and len(item["message"]) > 4000:
                raise EitaaYarError("متن انتشار باید حداکثر ۴۰۰۰ نویسه باشد.")
            if not self.store.verify_approval_payload(
                approval_id, item["destination"], item["message"], attachments=attachment_paths
            ):
                raise EitaaYarError("هش مقصد، متن یا رسانه با نسخه تأییدشده یکسان نیست؛ ارسال مسدود شد.")
            approved_hashes = sorted(asset["sha256"] for asset in approved_assets)
            matching_drafts = []
            for draft in self.operations.list_content_drafts():
                if (
                    draft["channel"] != "eitaa"
                    or draft["body"] != item["message"]
                    or not self.operations.content_is_ready_for_owner_approval(draft)
                ):
                    continue
                current_assets = self.operations.list_content_assets(draft["id"])
                if sorted(asset["sha256"] for asset in current_assets) != approved_hashes:
                    continue
                if all(self.operations.verify_content_asset(asset) for asset in current_assets):
                    self.operations.validate_content_disclosure(draft["id"])
                    matching_drafts.append(draft)
            if len(matching_drafts) != 1:
                raise EitaaYarError(
                    "باید دقیقاً یک پیش‌نویس ایتای منطبق با متن و رسانه تأییدشده وجود داشته باشد؛ ارسال مسدود شد."
                )
            self.operations.validate_content_claim_review(matching_drafts[0]["id"])
            token = self.eitaayar_token_store.load()
            # A durable SQLite primary-key claim prevents concurrent processes
            # from sending this approval more than once.
            if not self.store.claim_eitaayar_publication(approval_id):
                raise EitaaYarError(
                    "این تأیید قبلاً برای انتشار رزرو شده است؛ برای جلوگیری از ارسال تکراری، دوباره ارسال نمی‌شود."
                )
        except (EitaaYarError, OSError, ValueError, KeyError) as exc:
            self._publishing_approvals.discard(approval_id)
            messagebox.showerror("انتشار متوقف شد", str(exc), parent=self.root)
            return

        self.mission_status.configure(text="تأیید ثبت شد؛ درخواست انتشار در پس‌زمینه ارسال می‌شود…")

        def worker():
            result = None
            error = None
            preflight_error = None
            try:
                client = EitaaYarClient(token)
                result = (
                    client.send_file(
                        channel, Path(attachment_paths[0]), caption=item["message"],
                        expected_sha256=approved_assets[0]["sha256"],
                    )
                    if attachment_paths
                    else client.send_message(channel, item["message"])
                )
                if result.chat_type != "public" or result.chat_username.lstrip("@") != channel:
                    raise EitaaYarError(
                        "API پیام را پذیرفت اما پاسخ، همان کانال عمومی تأییدشده را مشخص نکرد؛ "
                        "ارسال تکرار نشود و کانال را دستی بررسی کن."
                    )
            except EitaaYarPreflightError as exc:
                preflight_error = str(exc)
            except Exception as exc:
                error = str(exc)

            def finish():
                self._publishing_approvals.discard(approval_id)
                if preflight_error:
                    self.store._event(
                        "eitaayar.message_send_failed_before_network", approval_id, preflight_error
                    )
                    self.store.db.commit()
                    messagebox.showerror(
                        "ارسال انجام نشد",
                        f"{preflight_error}\n\nهیچ درخواست شبکه‌ای ارسال نشد. "
                        "این تأیید یک‌بارمصرف باقی می‌ماند؛ پس از اصلاح فایل، درخواست تأیید تازه بساز.",
                        parent=self.root,
                    )
                    self.mission_status.configure(
                        text="فایل پیش از ارسال رد شد؛ هیچ درخواستی به ایتایار نرفت. پس از اصلاح، تأیید تازه بساز."
                    )
                    return
                if error:
                    self.store._event("eitaayar.message_send_failed_or_ambiguous", approval_id, error)
                    self.store.db.commit()
                    messagebox.showerror(
                        "نتیجه انتشار قطعی نیست",
                        f"{error}\n\nبرای جلوگیری از ارسال تکراری، درخواست دوباره فرستاده نشد. "
                        "ابتدا کانال را دستی بررسی کن.",
                        parent=self.root,
                    )
                    self.mission_status.configure(text="نتیجه انتشار مبهم یا ناموفق است؛ پیش از هر اقدام، کانال را دستی بررسی کن.")
                    return
                self.store._event(
                    "eitaayar.message_sent", approval_id,
                    f"message_id={result.message_id}; chat_id={result.chat_id}; username={result.chat_username}",
                )
                self.store.db.commit()
                messagebox.showinfo(
                    "پاسخ API ایتایار موفق بود",
                    f"درخواست ارسال با موفقیت پذیرفته شد.\nشناسه پیام: {result.message_id or 'در پاسخ نبود'}\n"
                    f"شناسه مقصد بازگشتی: {result.chat_id or 'در پاسخ نبود'}\n"
                    f"نام کاربری مقصد: {result.chat_username or 'در پاسخ نبود'}\n\n"
                    "برای تأیید نمایش عمومی، کانال را بازبینی کن. در صورت ابهام، ویترین پیام را خودکار تکرار نمی‌کند.",
                    parent=self.root,
                )
                self.mission_status.configure(text="API انتشار را پذیرفت؛ نمایش عمومی پست را در کانال بررسی کن.")
                self.refresh()

            try:
                self.root.after(0, finish)
            except tk.TclError:
                self._publishing_approvals.discard(approval_id)

        try:
            threading.Thread(target=worker, daemon=True).start()
        except Exception as exc:
            # The durable send_started marker remains; do not retry an uncertain start.
            self._publishing_approvals.discard(approval_id)
            self.store._event("eitaayar.message_send_failed_or_ambiguous", approval_id, str(exc))
            self.store.db.commit()
            messagebox.showerror(
                "شروع ارسال ناموفق بود",
                "فرایند پس‌زمینه آغاز نشد. برای جلوگیری از ارسال تکراری، این تأیید دوباره استفاده نمی‌شود.",
                parent=self.root,
            )

    def _poll_due_content_publications(self):
        try:
            self.operations.expire_overdue_content_schedules(max_late_minutes=15)
            for item in self.operations.list_due_content_calendar(max_late_minutes=15):
                if item["id"] not in self._scheduled_publications_running:
                    self._dispatch_scheduled_content(item["id"])
        except Exception as exc:
            try:
                self.mission_status.configure(text=f"بررسی تقویم انتشار ناموفق بود: {exc}")
            except tk.TclError:
                pass
        try:
            self.root.after(30000, self._poll_due_content_publications)
        except tk.TclError:
            pass

    def _dispatch_scheduled_content(self, schedule_id: str):
        item = self.operations.get_content_calendar_item(schedule_id)
        if not item or item["status"] != "planned" or item["publication_state"] != "ready":
            return
        if item.get("owner_approved") != 1:
            self.mission_status.configure(
                text="زمان‌بندی فاقد ثبت تأیید صریح مالک است؛ هیچ درخواست شبکه‌ای ارسال نشد."
            )
            return
        disabled_reason = (
            "انتشار زمان‌بندی‌شده در این نسخه غیرفعال است؛ هیچ درخواست شبکه‌ای ارسال نشد."
        )
        if self.operations.begin_scheduled_publication(schedule_id):
            self.operations.fail_scheduled_publication(
                schedule_id, disabled_reason, ambiguous=False
            )
        self.mission_status.configure(text=disabled_reason)

    def _popup_edit(self, approval_id, window):
        window.destroy()
        self.edit_approval_by_id(approval_id)

    def _ai_tab(self):
        ttk.Button(self.ai_tab, text="بازگشت به صفحه اصلی", command=self.show_home).pack(anchor="w", pady=(0, 8))
        ttk.Label(self.ai_tab, text="تنظیمات و اتصال‌ها",
                  style="Title.TLabel").pack(anchor="e", pady=(4, 12))
        self.settings_notebook = ttk.Notebook(self.ai_tab)
        self.settings_notebook.pack(fill="both", expand=True)
        self.ai_services_tab = ttk.Frame(self.settings_notebook, padding=12)
        self.eitaayar_tab = ttk.Frame(self.settings_notebook, padding=12)
        self.firefox_tab = ttk.Frame(self.settings_notebook, padding=12)
        self.settings_notebook.add(self.ai_services_tab, text="هوش مصنوعی")
        self.settings_notebook.add(self.eitaayar_tab, text="اتصال ایتایار")
        self.settings_notebook.add(self.firefox_tab, text="اتصال Firefox")
        ttk.Label(self.ai_services_tab, text="مسیرهای هوش مصنوعی و وضعیت اتصال",
                  style="Section.TLabel").pack(anchor="e", pady=(4, 12))
        warning = (
            "مسیر اصلی هوش مصنوعی: ChatGPT Web با حساب رایگان شما در نمایه انتخاب‌شده Firefox (به‌صورت پیش‌فرض نمایه پیش‌فرض فعلی). "
            "گفت‌وگوی متنی رایگان است؛ دسترسی مدل‌ها و ابزارها، سرعت و محدودیت‌ها ممکن است با ظرفیت و سیاست حساب تغییر کند. "
            "اگر محدودیت رایگان تمام شد، صبر کن تا بازنشانی شود؛ هیچ ارتقا، پرداخت یا گزینه پولی را فعال نکن.\n"
            "در حالت خودکارِ مجاز، ویترین پرامپت مأموریت را در صفحه قابل‌مشاهده ChatGPT وارد و ارسال می‌کند، پاسخ همان مأموریت را دریافت و به‌صورت پیش‌نویس ذخیره می‌کند. ورود به حساب همچنان با خودت است.\n"
            "مسیر API رایگان Groq جداگانه و تا تکمیل تأییدهای حریم خصوصی، ZDR، طرح رایگان و کلید محلی قفل می‌ماند. "
            "آزمون اتصال حساب، وجود کادر گفت‌وگو را بررسی می‌کند و تضمین سهمیه یا کیفیت پاسخ نیست.\n"
            "متن و فایل ارسالی به سرویس OpenAI می‌رود. اطلاعات محرمانه، پیام خصوصی مشتری، رمز یا داده مالی را بدون مجوز و بررسی تنظیمات حریم خصوصی وارد نکن."
        )
        ttk.Label(self.ai_services_tab, text=warning, justify="right", style="Muted.TLabel",
                  wraplength=980).pack(anchor="e", fill="x", pady=(0, 14))
        selector = ttk.Frame(self.ai_services_tab)
        selector.pack(anchor="e", fill="x", pady=6)
        ttk.Label(selector, text="سرویس‌دهنده:", style="Section.TLabel").pack(side="right", padx=6)
        labels = {key: value["label"] for key, value in AI_WEB_PROVIDERS.items()}
        self.ai_provider_var = tk.StringVar(value=labels.get(self.ai_provider_id, labels[DEFAULT_AI_PROVIDER]))
        self.ai_provider_combo = ttk.Combobox(
            selector, textvariable=self.ai_provider_var, state="readonly",
            values=list(labels.values()), width=48, justify="right",
        )
        self.ai_provider_combo.pack(side="right", padx=5)
        self.ai_provider_combo.bind("<<ComboboxSelected>>", self._save_ai_provider)
        ttk.Button(selector, text="اتصال و بررسی حساب ChatGPT", command=self.check_chatgpt_web_connection,
                   style="Accent.TButton").pack(side="right", padx=5)
        ttk.Button(selector, text="آزمون دسترسی همین اینترنت", command=self.probe_selected_ai_provider).pack(side="right", padx=5)
        self.ai_provider_info = ttk.Label(
            self.ai_services_tab, text="", style="Muted.TLabel", justify="right", wraplength=980
        )
        self.ai_provider_info.pack(anchor="e", fill="x", pady=8)
        self.ai_status = ttk.Label(
            self.ai_services_tab,
            text="برای بررسی واقعی دسترسی، VPN را خاموش کن و «آزمون دسترسی همین اینترنت» را بزن.",
            style="Muted.TLabel", wraplength=980,
        )
        self.ai_status.pack(anchor="e", fill="x", pady=8)
        consent_panel = ttk.LabelFrame(
            self.ai_services_tab, text="اجرای خودکار مأموریت با ChatGPT Web", padding=12
        )
        consent_panel.pack(fill="x", pady=(8, 12))
        self.chatgpt_web_auto_send_var = tk.BooleanVar(
            value=self.store.get_setting("chatgpt_web_auto_send", "0") == "1"
        )
        ttk.Checkbutton(
            consent_panel,
            text="اجازه می‌دهم ویترین پرامپت مأموریت را در حساب ChatGPT من ارسال و پاسخ همان مأموریت را دریافت کند.",
            variable=self.chatgpt_web_auto_send_var,
            command=self._save_chatgpt_web_auto_send_consent,
            style="Scope.TCheckbutton",
        ).pack(anchor="e", fill="x")
        self.chatgpt_web_consent_status = ttk.Label(
            consent_panel,
            text=(
                "اجرای خودکار فعال است؛ هر مأموریت داخلی از حساب ChatGPT واردشده استفاده می‌کند."
                if self.store.get_setting("chatgpt_web_auto_send", "0") == "1"
                else "اجرای خودکار خاموش است؛ ارسال پرامپت و ثبت پاسخ به روش دستی انجام می‌شود."
            ),
            style="Muted.TLabel", justify="right", wraplength=950,
        )
        self.chatgpt_web_consent_status.pack(anchor="e", fill="x", pady=(6, 0))
        ttk.Label(
            consent_panel,
            text="این اجازه یک‌باره است و برای مراحل داخلی تکرار نمی‌شود. متن مأموریت، مشخصات کانال، شواهد عمومی و متن استخراج‌شده از مستندات انتخابی به ChatGPT ارسال می‌شود. ورود به حساب را خودت انجام می‌دهی؛ هیچ کوکی یا رمز عبوری خوانده نمی‌شود. ویترین پیام خصوصی ایتا را نمی‌خواند؛ اما متن هر سندی که خودت پیوست می‌کنی ارسال می‌شود، پس اطلاعات محرمانه و شخصی را پیش از انتخاب حذف کن. پاسخ فقط پیش‌نویس محلی است؛ انتشار کانال در مرحله‌ای جداگانه و فقط با تأیید نهایی مالک انجام می‌شود. اگر رابط ChatGPT تغییر کند یا ارسال/دریافت قابل‌تأیید نباشد، ویترین متوقف می‌شود و ادعای موفقیت نمی‌کند.",
            style="Muted.TLabel", justify="right", wraplength=950,
        ).pack(anchor="e", fill="x", pady=(6, 0))
        controls = ttk.Frame(self.ai_services_tab)
        controls.pack(anchor="e", pady=8)
        ttk.Button(controls, text="ثبت پاسخ مأموریت انتخاب‌شده",
                   command=self.import_web_ai_response).pack(side="right", padx=4)
        self._show_ai_provider_info()
        self._build_groq_controls()
        self._build_eitaayar_controls()
        self._build_firefox_profile_controls(self.firefox_tab)

    def _build_firefox_profile_controls(self, parent):
        panel = ttk.LabelFrame(
            parent, text="نمایه Firefox مورد استفاده ویترین", padding=12
        )
        panel.pack(fill="x", pady=(8, 8))
        ttk.Label(
            panel,
            text=(
                "برای حفظ نشست واردشده، نمایه پیش‌فرض فعلی Firefox به‌صورت پیش‌فرض انتخاب می‌شود. "
                "می‌توانی هر نمایه ثبت‌شده دیگری را هم انتخاب کنی. اگر Firefox با نمایه انتخابی باز است "
                "ولی کنترل‌گر ویترین فعال نیست، ابتدا همه پنجره‌های همان نمایه را ببند و سپس اتصال را دوباره بزن. "
                "ویترین فقط صفحه قابل‌مشاهده را کنترل می‌کند و کوکی، رمز یا توکن مرورگر را نمی‌خواند."
            ),
            style="Muted.TLabel", justify="right", wraplength=900,
        ).pack(anchor="e", fill="x", pady=(0, 8))
        profile_row = ttk.Frame(panel)
        profile_row.pack(fill="x", pady=4)
        ttk.Label(profile_row, text="نمایه ثبت‌شده Firefox:").pack(side="right", padx=5)
        self.profile_choice = tk.StringVar(value=self.browser.profile_name)
        self.profile_combo = ttk.Combobox(
            profile_row, textvariable=self.profile_choice, state="readonly",
            width=38, justify="left",
        )
        self.profile_combo.pack(side="right", padx=5)
        profile_actions = ttk.Frame(panel)
        profile_actions.pack(anchor="e", pady=4)
        ttk.Button(
            profile_actions, text="به‌روزرسانی فهرست",
            command=self._refresh_firefox_profiles,
        ).pack(side="right", padx=4)
        ttk.Button(
            profile_actions, text="ثبت نمایه انتخاب‌شده",
            command=self._save_firefox_profile, style="Accent.TButton",
        ).pack(side="right", padx=4)
        ttk.Button(
            profile_actions, text="مدیر نمایه‌های Firefox",
            command=self._open_firefox_profile_manager,
        ).pack(side="right", padx=4)
        self.profile_status = ttk.Label(
            panel, text="", style="Muted.TLabel",
            justify="right", wraplength=900,
        )
        self.profile_status.pack(anchor="e", fill="x", pady=(6, 0))
        self._refresh_firefox_profiles()

    def _build_groq_controls(self):
        panel = ttk.LabelFrame(self.ai_services_tab, text="اتصال API با کنترل حریم خصوصی", padding=12)
        panel.pack(fill="x", pady=12)
        ttk.Label(panel, text=(
            "Groq استنتاج را پیش‌فرض نگه نمی‌دارد، اما ممکن است برای پایش خطا/سوءاستفاده تا ۳۰ روز ثبت کند. "
            "ZDR این ثبت را غیرفعال می‌کند. پردازش ابری در آمریکا انجام می‌شود. "
            "داده خصوصی مشتری و اطلاعات محرمانه در این نسخه همیشه مسدود است."
        ), style="Muted.TLabel", justify="right", wraplength=950).pack(anchor="e", fill="x")
        consent = self.groq_ai.consent()
        self.groq_consent_vars = {
            "provider_authorized": tk.BooleanVar(value=consent.provider_authorized),
            "free_tier_confirmed": tk.BooleanVar(value=consent.free_tier_confirmed),
            "zdr_confirmed": tk.BooleanVar(value=consent.zdr_confirmed),
            "us_processing_accepted": tk.BooleanVar(value=consent.us_processing_accepted),
        }
        labels = {
            "provider_authorized": "استفاده از Groq را می‌پذیرم.",
            "free_tier_confirmed": "حساب فقط روی Free می‌ماند؛ روش پرداخت یا ارتقای پولی فعال نمی‌کنم.",
            "zdr_confirmed": "فعال‌بودن ZDR را شخصاً در حساب Groq بررسی و تأیید کرده‌ام.",
            "us_processing_accepted": "پردازش ابری در آمریکا را می‌پذیرم.",
        }
        for key, label in labels.items():
            ttk.Checkbutton(panel, text=label, variable=self.groq_consent_vars[key]).pack(anchor="e", pady=2)
        model_row = ttk.Frame(panel)
        model_row.pack(fill="x", pady=6)
        ttk.Label(model_row, text="شناسه مدل Groq:").pack(side="right", padx=5)
        from .ai_provider import SUGGESTED_MODELS
        self.groq_model_var = tk.StringVar(value=self.groq_ai.selected_model())
        ttk.Combobox(
            model_row, textvariable=self.groq_model_var, values=SUGGESTED_MODELS,
            width=42, justify="left", state="readonly",
        ).pack(side="right", padx=5)
        ttk.Label(
            model_row, text="فقط GPT-OSS 120B و GPT-OSS 20B در اجرای تولیدی مجازند؛ مدل‌های بازنشسته و Preview فعال نیستند.",
            style="Muted.TLabel",
        ).pack(side="right", padx=8)
        row = ttk.Frame(panel)
        row.pack(fill="x", pady=6)
        ttk.Label(row, text="کلید API (رمزگذاری‌شده با Windows DPAPI):").pack(side="right", padx=5)
        self.groq_key_var = tk.StringVar()
        ttk.Entry(row, textvariable=self.groq_key_var, show="•", width=42).pack(side="right", padx=5)
        actions = ttk.Frame(panel)
        actions.pack(anchor="e")
        ttk.Button(actions, text="ذخیره تأییدها و کلید", command=self.save_groq_settings).pack(side="right", padx=4)
        ttk.Button(actions, text="آزمون اتصال و کیفیت فارسی", command=self.run_groq_benchmark,
                   style="Accent.TButton").pack(side="right", padx=4)
        ttk.Button(actions, text="حذف کلید", command=self.delete_groq_key).pack(side="right", padx=4)
        ttk.Button(actions, text="تنظیم ZDR", command=lambda: self.open_browser(
            "https://console.groq.com/settings/data-controls"
        )).pack(side="right", padx=4)
        ttk.Button(actions, text="ساخت کلید API", command=lambda: self.open_browser(
            "https://console.groq.com/keys"
        )).pack(side="right", padx=4)
        self.groq_status = ttk.Label(panel, text=(
            "کلید ذخیره شده است." if self.groq_ai.secret_store.path.is_file()
            else "اتصال تا تکمیل چهار تأیید و ثبت کلید قفل است."
        ), style="Muted.TLabel", wraplength=950, justify="right")
        self.groq_status.pack(anchor="e", fill="x", pady=5)

    def save_groq_settings(self):
        consent = AIConsent(**{key: bool(var.get()) for key, var in self.groq_consent_vars.items()})
        try:
            self.groq_ai.set_consent(consent)
            self.groq_ai.set_model(self.groq_model_var.get().strip())
            key = self.groq_key_var.get().strip()
            if key:
                if not consent.complete:
                    raise AIProviderError("برای ثبت کلید، هر چهار تأیید باید کامل باشد.")
                self.groq_ai.save_api_key(key)
                self.groq_key_var.set("")
            self.groq_status.configure(text=(
                "تنظیمات ذخیره شد. وضعیت واقعی ZDR از API قابل راستی‌آزمایی نیست و تیک آن ثبت تأیید مالک است."
            ))
        except AIProviderError as exc:
            messagebox.showerror("تنظیم هوش مصنوعی", str(exc), parent=self.root)

    def delete_groq_key(self):
        self.groq_ai.clear_api_key()
        self.groq_status.configure(text="کلید رمزگذاری‌شده از رایانه حذف شد.")

    def run_groq_benchmark(self):
        if not self.groq_ai.is_ready():
            messagebox.showwarning("اتصال قفل است", "چهار تأیید را ثبت و کلید API را ذخیره کن.", parent=self.root)
            return
        self.groq_status.configure(text="آزمون مصنوعی فارسی در حال اجراست؛ داده مشتری ارسال نمی‌شود.")
        cases = [
            ("نگارش فارسی", "یک پیام کوتاه و حرفه‌ای فارسی برای معرفی یک ابزار نرم‌افزاری بنویس؛ ادعای اثبات‌نشده نداشته باش."),
            ("تحلیل", "سه فرضیه برای افت تعامل یک کانال بنویس و برای هرکدام راه راستی‌آزمایی پیشنهاد بده. فرضیه را از واقعیت جدا کن."),
            ("دقت دستور", "فقط JSON معتبر با کلیدهای summary و risks برگردان؛ summary فارسی و risks آرایه‌ای شامل دو مورد باشد."),
        ]
        models = [PRIMARY_MODEL, *EVALUATION_ONLY_MODELS]
        def worker():
            worker_store = None
            try:
                worker_store, worker_provider = self._open_worker_groq_provider()
                rows = []
                for model in models:
                    for label, prompt in cases:
                        result = worker_provider.evaluate(model=model, prompt=prompt)
                        rows.append(f"## {model} — {label}\n{result['content']}\n")
                from datetime import datetime
                folder = app_data_dir() / "ai-evaluations"
                folder.mkdir(parents=True, exist_ok=True)
                target = folder / f"persian-benchmark-{datetime.now().strftime('%Y%m%d-%H%M%S')}.md"
                target.write_text(
                    "# آزمون مصنوعی کیفیت فارسی\n\n"
                    "این آزمون مقایسه اولیه است، نه گواهی کیفیت. Qwen فقط نامزد ارزیابی است و وارد مسیر تولیدی نشده.\n\n"
                    + "\n".join(rows), encoding="utf-8"
                )
                self.root.after(0, lambda: self.groq_status.configure(text=f"گزارش آزمون ذخیره شد: {target}"))
                self.root.after(0, lambda: messagebox.showinfo("آزمون پایان یافت", f"گزارش شش پاسخ مصنوعی:\n{target}", parent=self.root))
            except Exception as exc:
                safe = str(exc)
                self.root.after(0, lambda: self.groq_status.configure(text=f"آزمون متوقف شد: {safe}"))
            finally:
                if worker_store is not None:
                    try:
                        worker_store.close()
                    except Exception:
                        pass
        try:
            threading.Thread(target=worker, name="Vitrin-Groq-Benchmark", daemon=True).start()
        except RuntimeError as exc:
            self.groq_status.configure(text=f"شروع آزمون Groq ناموفق بود: {exc}")

    def _clear_eitaayar_attestation_after_edit(self, *_args):
        if getattr(self, "_saving_eitaayar_settings", False):
            return
        variable = getattr(self, "eitaayar_channel_attestation_var", None)
        if variable is not None:
            variable.set(False)

    def _build_eitaayar_controls(self):
        panel = ttk.LabelFrame(self.eitaayar_tab, text="اتصال ایتایار و انتشار تأییدشده کانال", padding=12)
        panel.pack(fill="x", pady=12)
        ttk.Label(
            panel,
            text="توکن را از پنل ایتایار دریافت کن و نام کاربری عمومی کانال را وارد کن. توکن فقط با DPAPI ویندوز برای همین کاربر رمزگذاری می‌شود. "
                 "بررسی اتصال فقط getMe و صفحه عمومی را بدون ارسال می‌سنجد. باید در پنل ایتایار همین مقصد را به‌عنوان کانال ثبت کرده و این موضوع را تأیید کنی. "
                 "هر پست و فایل فقط پس از نمایش مقصد و محتوای دقیق، با تأیید نهایی تو ارسال می‌شود؛ پیام خصوصی و ارسال خودکار مجاز نیست.",
            style="Muted.TLabel", justify="right", wraplength=950,
        ).pack(anchor="e", fill="x", pady=(0, 8))
        token_row = ttk.Frame(panel)
        token_row.pack(fill="x", pady=4)
        ttk.Label(token_row, text="توکن ایتایار:").pack(side="right", padx=5)
        self.eitaayar_token_var = tk.StringVar()
        self.eitaayar_token_var.trace_add("write", self._clear_eitaayar_attestation_after_edit)
        ttk.Entry(token_row, textvariable=self.eitaayar_token_var, show="•", width=54).pack(side="right", padx=5)
        channel_row = ttk.Frame(panel)
        channel_row.pack(fill="x", pady=4)
        ttk.Label(channel_row, text="نام کاربری عمومی کانال:").pack(side="right", padx=5)
        self.eitaayar_channel_var = tk.StringVar(value=self._default_eitaayar_channel_id())
        ttk.Entry(channel_row, textvariable=self.eitaayar_channel_var, width=40, justify="left").pack(side="right", padx=5)
        self.eitaayar_channel_var.trace_add("write", self._clear_eitaayar_attestation_after_edit)
        self.eitaayar_channel_attestation_var = tk.BooleanVar(
            value=self._eitaayar_channel_attestation_is_current(self._default_eitaayar_channel_id())
        )
        ttk.Checkbutton(
            panel,
            text=(
                "تأیید می‌کنم همین نام کاربری در بخش «کانال‌ها»ی پنل ایتایار ثبت شده و مقصد، "
                "کانال عمومی ویترین است؛ نه گروه و نه حساب شخصی. بات اجازه انتشار در این کانال را دارد."
            ),
            variable=self.eitaayar_channel_attestation_var,
            wraplength=940,
            justify="right",
        ).pack(anchor="e", fill="x", pady=(8, 4))
        ttk.Label(
            panel,
            text=(
                "مستندات رسمی ایتایار chat_id را شناسه گروه/کانال ثبت‌شده در پنل معرفی می‌کند؛ "
                "این تأیید مالک برای محدودکردن مقصد به کانال انتخاب‌شده لازم است. "
                "هر پست و فایل همچنان پیش از ارسال در پنجره جداگانه نمایش داده و فقط با تأیید نهایی تو ارسال می‌شود."
            ),
            style="Muted.TLabel", justify="right", wraplength=940,
        ).pack(anchor="e", fill="x", pady=(0, 6))
        actions = ttk.Frame(panel)
        actions.pack(anchor="e", pady=5)
        ttk.Button(actions, text="ذخیره اتصال", command=self.save_eitaayar_settings).pack(side="right", padx=4)
        ttk.Button(actions, text="بررسی اتصال (بدون ارسال آزمایشی)",
                   command=self.test_eitaayar_connection, style="Accent.TButton").pack(side="right", padx=4)
        ttk.Button(actions, text="حذف توکن", command=self.delete_eitaayar_token).pack(side="right", padx=4)
        self.eitaayar_status = ttk.Label(
            panel,
            text="توکن ایتایار ثبت نشده است." if not self.eitaayar_token_store.path.is_file()
                 else "توکن رمزگذاری‌شده موجود است؛ برای آزمون اتصال اقدام کن.",
            style="Muted.TLabel", justify="right", wraplength=950,
        )
        self.eitaayar_status.pack(anchor="e", fill="x", pady=4)

    def save_eitaayar_settings(self):
        channel = self.eitaayar_channel_var.get()
        try:
            normalized_channel = EitaaYarClient.validate_chat_id(channel)
            token = self.eitaayar_token_var.get().strip()
            if token:
                self.eitaayar_token_store.save(token)
                self._saving_eitaayar_settings = True
                try:
                    self.eitaayar_token_var.set("")
                finally:
                    self._saving_eitaayar_settings = False
            elif not self.eitaayar_token_store.path.is_file():
                raise EitaaYarError("ابتدا توکن ایتایار را وارد کن.")
            self.store.set_setting("eitaayar_channel_id", normalized_channel)
            # Every save invalidates old checks. The explicit owner attestation,
            # when checked, is rebound to this exact destination, revision and token.
            revision = self._invalidate_eitaayar_verification()
            attestation_var = getattr(self, "eitaayar_channel_attestation_var", None)
            if attestation_var is not None and bool(attestation_var.get()):
                current_token = self.eitaayar_token_store.load()
                fingerprint = hashlib.sha256(current_token.encode("utf-8")).hexdigest()
                self.store.set_setting("eitaayar_attested_channel", normalized_channel)
                self.store.set_setting("eitaayar_attested_revision", str(revision))
                self.store.set_setting("eitaayar_attested_token_sha256", fingerprint)
            self.eitaayar_status.configure(
                text=(
                    "تنظیمات ذخیره شد؛ بررسی بدون ارسال getMe و صفحه عمومی را اجرا کن. "
                    "انتشار فقط پس از تطبیق مقصد، تأیید ثبت کانال در پنل و تأیید نهایی هر پست انجام می‌شود."
                )
            )
            self._refresh_eitaayar_channel_status()
            return True
        except (EitaaYarError, OSError) as exc:
            messagebox.showerror("تنظیم اتصال ایتایار", str(exc), parent=self.root)
            return False

    def delete_eitaayar_token(self):
        self.eitaayar_token_store.delete()
        self._invalidate_eitaayar_verification()
        if hasattr(self, "eitaayar_channel_attestation_var"):
            self.eitaayar_channel_attestation_var.set(False)
        self.eitaayar_status.configure(text="توکن رمزگذاری‌شده و تأیید مقصد کانال از این رایانه حذف شدند.")
        self._refresh_eitaayar_channel_status()

    def test_eitaayar_connection(self):
        try:
            if not self.save_eitaayar_settings():
                return
            if not self.eitaayar_token_store.path.is_file():
                return
            token = self.eitaayar_token_store.load()
            channel = EitaaYarClient.validate_chat_id(self.eitaayar_channel_var.get())
        except (EitaaYarError, OSError):
            return
        self.eitaayar_status.configure(
            text="در حال بررسی getMe و صفحه عمومی کانال؛ هیچ پیام آزمایشی ارسال نمی‌شود…"
        )
        verification_revision = self._eitaayar_verification_revision()
        token_fingerprint = hashlib.sha256(token.encode("utf-8")).hexdigest()

        def worker():
            try:
                bot = EitaaYarClient(token).get_me()
                snapshot = PublicEitaaChannelReader().fetch(channel, max_pages=1)
                if snapshot.username != channel or not snapshot.posts:
                    raise EitaaYarError("صفحه مقصد به‌عنوان کانال عمومی دارای پست تأیید نشد.")
                bot_identity = (
                    f"@{bot.username}" if bot.username
                    else f"شناسه {bot.bot_id or 'نامشخص'}"
                )
                detail = (
                    f"هویت بات {bot_identity} با getMe پاسخ داد و صفحه عمومی @{channel.lstrip('@')} "
                    f"با {len(snapshot.posts)} پست به همان نام کاربری تطبیق دارد. این نتیجه فقط تشخیصی است؛ "
                    "این بررسی به‌تنهایی نوع مقصد API یا مجوز بات را ثابت نمی‌کند؛ "
                    "انتشار فقط پس از تأیید مالک درباره ثبت کانال در پنل ایتایار و تأیید نهایی هر پست انجام می‌شود."
                )
                verified = True
            except Exception as exc:
                detail = f"بررسی getMe یا صفحه عمومی ناموفق بود: {exc}"
                verified = False

            def finish():
                current_revision = self._eitaayar_verification_revision()
                if current_revision != verification_revision:
                    verified_now = False
                    detail_now = "تنظیمات اتصال هنگام آزمون تغییر کرده‌اند؛ نتیجه قدیمی نادیده گرفته شد. آزمون را دوباره اجرا کن."
                else:
                    current_channel = self.store.get_setting("eitaayar_channel_id", "")
                    try:
                        current_token = self.eitaayar_token_store.load()
                        current_fingerprint = hashlib.sha256(current_token.encode("utf-8")).hexdigest()
                    except (EitaaYarError, OSError):
                        current_fingerprint = ""
                    verified_now = bool(
                        verified and current_channel == channel
                        and current_fingerprint == token_fingerprint
                    )
                    detail_now = (
                        detail if verified_now else
                        detail if not verified else
                        "توکن یا مقصد هنگام آزمون تغییر کرده است؛ نتیجه قدیمی نادیده گرفته شد."
                    )
                # Diagnostic markers are deliberately separate from the legacy
                # publication-authorization keys. A getMe + public-page check
                # must never leave a marker that an older build could interpret
                # as permission to send.
                self.store.set_setting("eitaayar_verified_channel", "")
                self.store.set_setting("eitaayar_verified_revision", "")
                self.store.set_setting("eitaayar_verified_token_sha256", "")
                self.store.set_setting("eitaayar_diagnostic_channel", channel if verified_now else "")
                self.store.set_setting(
                    "eitaayar_diagnostic_revision", str(verification_revision) if verified_now else ""
                )
                self.store.set_setting(
                    "eitaayar_diagnostic_token_sha256", token_fingerprint if verified_now else ""
                )
                self.eitaayar_status.configure(text=detail_now)
                self._refresh_eitaayar_channel_status()

            try:
                self.root.after(0, finish)
            except tk.TclError:
                pass

        try:
            threading.Thread(
                target=worker, name="Vitrin-EitaaYar-Diagnostic", daemon=True
            ).start()
        except RuntimeError as exc:
            self.eitaayar_status.configure(
                text=f"شروع بررسی تشخیصی ایتایار ناموفق بود: {exc}"
            )
            messagebox.showerror(
                "شروع بررسی ایتایار ناموفق بود", str(exc), parent=self.root
            )

    def _save_ai_provider(self, _event=None):
        label = self.ai_provider_var.get()
        self.ai_provider_id = next(
            (key for key, value in AI_WEB_PROVIDERS.items() if value["label"] == label),
            DEFAULT_AI_PROVIDER,
        )
        self.store.set_setting("ai_web_provider", self.ai_provider_id)
        self._show_ai_provider_info()
        self.refresh_ai_status()

    def _show_ai_provider_info(self):
        if not hasattr(self, "ai_provider_info"):
            return
        provider = AI_WEB_PROVIDERS[self.ai_provider_id]
        self.ai_provider_info.configure(
            text=f"{provider['quota']}\n{provider['privacy']}\n{provider['evidence']}"
        )

    def open_selected_ai_provider(self):
        provider = AI_WEB_PROVIDERS[self.ai_provider_id]
        if not self.open_browser(provider["url"]):
            messagebox.showerror("بازکردن سایت ناموفق بود", self.browser.last_error, parent=self.root)

    def probe_selected_ai_provider(self):
        if self._ai_connection_check_running:
            return
        self._ai_connection_check_running = True
        self.ai_status.configure(text="در حال بررسی دسترسی سایت از اینترنت فعلی این رایانه…")

        def worker():
            ok, detail = probe_ai_provider(self.ai_provider_id)
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            status = "پاسخ دریافت شد" if ok else "دسترسی تأیید نشد"
            result = (
                f"{status} — {detail} — زمان آزمون: {stamp}. "
                "این آزمون فقط دسترسی صفحه اصلی را می‌سنجد و ورود حساب را تضمین نمی‌کند."
            )

            def finish():
                self._ai_connection_check_running = False
                if not self._closing:
                    self.ai_status.configure(text=result)

            try:
                self.root.after(0, finish)
            except tk.TclError:
                self._ai_connection_check_running = False

        try:
            threading.Thread(
                target=worker, name="Vitrin-AI-Reachability", daemon=True
            ).start()
        except RuntimeError as exc:
            self._ai_connection_check_running = False
            self.ai_status.configure(text=f"شروع آزمون دسترسی ناموفق بود: {exc}")

    def refresh_ai_status(self):
        if hasattr(self, "ai_status"):
            self.ai_status.configure(
                text=("مسیر فعلی: ChatGPT Web در Firefox. پس از فعال‌کردن اجازه یک‌باره، "
                      "ویترین می‌تواند پرامپت مأموریت را ارسال و پاسخ را به‌صورت پیش‌نویس وارد کند؛ "
                      "در غیر این صورت مسیر دستی فعال است.")
            )

    def update_task_status(self, status: str):
        selected = self.task_tree.selection()
        if not selected:
            messagebox.showinfo("انتخاب کار", "ابتدا یک کار را انتخاب کن.", parent=self.root)
            return
        task_id = selected[0]
        task = next((item for item in self.store.list_tasks() if item["id"] == task_id), None)
        if task is None:
            messagebox.showwarning("کار پیدا نشد", "این کار دیگر در فهرست وجود ندارد.", parent=self.root)
            return
        labels = {
            "active": "شروع کار", "done": "تکمیل کار", "blocked": "مسدود کردن کار",
            "queued": "بازگشایی کار", "cancelled": "لغو کار",
        }
        prompts = {
            "done": "نتیجه و مدرک/خروجی انجام کار را ثبت کن:",
            "blocked": "دلیل مسدود شدن و مانع فعلی را ثبت کن:",
            "cancelled": "دلیل لغو کار را ثبت کن:",
            "queued": "دلیل بازگشایی و ادامه دوباره کار را ثبت کن:",
        }
        note = ""
        if status in prompts:
            note = simpledialog.askstring(labels[status], prompts[status], parent=self.root) or ""
            if not note.strip():
                return
        try:
            self.store.update_task_status(task_id, status, note=note)
            self.refresh()
        except ValueError as exc:
            messagebox.showerror(labels.get(status, "تغییر وضعیت"), str(exc), parent=self.root)

    def add_task(self):
        title = simpledialog.askstring("کار جدید", "عنوان کار را وارد کن:", parent=self.root)
        if not title or not title.strip():
            return
        details = simpledialog.askstring("شرح کار", "توضیحات (اختیاری):", parent=self.root) or ""
        self.store.add_task(title, details)
        self.refresh()

    def open_browser(self, url: str) -> bool:
        if self.browser.open(url):
            return True
        if "ثبت نشده است" in self.browser.last_error:
            if messagebox.askyesno(
                "نمایه Firefox آماده نیست",
                self.browser.last_error + "\n\nآیا مدیر نمایه‌های Firefox باز شود؟",
                parent=self.root,
            ):
                self._open_firefox_profile_manager()
        else:
            messagebox.showerror(
                "بازکردن صفحه در Firefox ناموفق بود",
                self.browser.last_error or "Firefox نتوانست صفحه موردنظر را باز کند.",
                parent=self.root,
            )
        return False

    def refresh(self):
        tasks = self.store.list_tasks()
        mission_steps = self.missions.list_steps()
        self.task_count.configure(text=f"{len(tasks) + len(mission_steps)} فعالیت")
        for tree in (self.task_tree,):
            for item in tree.get_children():
                tree.delete(item)
        task_status_labels = {
            "queued": "در صف", "active": "در حال انجام", "blocked": "مسدود",
            "done": "تکمیل‌شده", "cancelled": "لغوشده",
        }
        mission_step_labels = {
            "waiting_for_executor": "در صف اجرا", "planned": "برنامه‌ریزی‌شده؛ اجرا نشده",
            "running": "در حال اجرا", "completed": "تکمیل‌شده",
            "failed": "ناموفق", "blocked": "مسدود",
        }
        for step in mission_steps:
            self.task_tree.insert(
                "", "end", iid="mission-" + step["id"],
                values=(mission_step_labels.get(step["status"], step["status"]),
                        step["created_at"][:16],
                        f"{step['mission_title']} — {step['title']}"),
            )
        for task in tasks:
            status_label = task_status_labels.get(task["status"], task["status"])
            details = task["title"] + " — " + task["details"]
            if task.get("result"):
                details += " | نتیجه: " + task["result"]
            if task.get("blocked_reason"):
                details += " | مانع: " + task["blocked_reason"]
            self.task_tree.insert("", "end", iid=task["id"],
                                  values=(status_label, task["created_at"][:16], details))
        self.refresh_workflow()
        self.refresh_missions()
        self.refresh_backup_status()
        self.refresh_business_summary()

    def close(self):
        self._closing = True
        self._eitaa_connect_generation = getattr(self, "_eitaa_connect_generation", 0) + 1
        for cancel_event in getattr(self, "_chatgpt_cancel_events", {}).values():
            cancel_event.set()
        try:
            path = self.store.backup_snapshot(app_data_dir() / "backups")
            self.backup_scheduler.mark_completed(path)
        except Exception as exc:
            messagebox.showwarning("پشتیبان‌گیری خودکار", f"پشتیبان‌گیری هنگام خروج ناموفق بود: {exc}", parent=self.root)
        self.store.close()
        self.root.destroy()


def main():
    root = tk.Tk()
    try:
        app = VitrinApp(root)
    except (DatabaseIntegrityError, ValueError) as exc:
        messagebox.showerror("راه‌اندازی ویترین", str(exc), parent=root)
        root.destroy()
        return
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()


if __name__ == "__main__":
    main()
