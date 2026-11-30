from __future__ import annotations

import sys
import os
import webbrowser
import hashlib
import re
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from pathlib import Path
from datetime import datetime

from .browser import (FirefoxProfile, EITAA_WEB, PROFILE_NAME, app_data_dir, AI_WEB_PROVIDERS, DEFAULT_AI_PROVIDER, probe_ai_provider)
from .store import Store, DatabaseIntegrityError
from .backup import BackupScheduler
from . import __version__
from .workflow import WorkflowEngine, WorkflowError
from .operations import BusinessOperations, OperationsError
from .quality import extract_urls
from .web_handoff import WebAIHandoff, WebAIHandoffError
from .ai_provider import AIConsent, AIProviderError, GroqAIProvider, WindowsDPAPISecretStore, PRIMARY_MODEL, EVALUATION_ONLY_MODELS
from .missions import MissionManager, MissionError, MISSION_SCOPES
from .mission_executor import GroqMissionExecutor, MissionExecutionError
from .research import ResearchError, build_channel_research_queries, collect_market_research, collect_market_pages, persist_research_results
from .eitaa import (MarionetteClient, inspect_eitaa_channel_page, EitaaConnectionError, EitaaPageError)
from .eitaa_public import (PublicEitaaChannelReader, PublicChannelError, build_public_post_inspiration_brief)
from .eitaayar import (
    EitaaYarClient, EitaaYarTokenStore, EitaaYarError,
    verify_eitaayar_destination, validate_eitaayar_channel_target,
)
from .channel_analytics import analyze_channel_topics, build_channel_performance_brief, extract_selected_topic_draft, summarize_public_channel


def resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / relative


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
        self.root.geometry("1280x820")
        self.root.minsize(1024, 700)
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
        self.backup_scheduler = BackupScheduler(self.store, app_data_dir() / "backups")
        self._backup_error_shown = False
        self.workflow = WorkflowEngine(self.store)
        self.operations = BusinessOperations(self.store)
        self.operations.reconcile_interrupted_publications()
        self.missions = MissionManager(self.store)
        self.browser = FirefoxProfile(PROFILE_NAME)
        self._notified_pending = set()
        self._active_approval_popup = None
        self.web_handoff = WebAIHandoff(self.store, app_data_dir() / "deliveries")
        self.groq_ai = GroqAIProvider(self.store, WindowsDPAPISecretStore(app_data_dir() / "secrets" / "groq.key.dpapi"))
        self.mission_executor = GroqMissionExecutor(self.missions, self.groq_ai, app_data_dir() / "deliveries")
        self.eitaayar_token_store = EitaaYarTokenStore(app_data_dir() / "secrets" / "eitaayar.token.dpapi")
        self._api_mission_running = set()
        self._research_running = set()
        self._scheduled_publications_running = set()
        self._public_channel_read_running = False
        self._start_running = False
        self.ai_provider_id = self.store.get_setting("ai_web_provider", DEFAULT_AI_PROVIDER)
        # Migrate the previous application-selected defaults to ChatGPT Web.
        # This catalogue intentionally contains only the quality-first free path.
        if self.ai_provider_id not in AI_WEB_PROVIDERS:
            self.ai_provider_id = DEFAULT_AI_PROVIDER
            self.store.set_setting("ai_web_provider", self.ai_provider_id)
        self._style()
        self._build()
        self.refresh()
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
        style.configure("TCheckbutton", background=BG, foreground=TEXT)
        style.map("TCheckbutton", background=[("active", BG)])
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
        self.home_shell = ttk.Frame(self.root)
        self.home_shell.pack(fill="both", expand=True)
        self.home_canvas = tk.Canvas(
            self.home_shell, background=BG, highlightthickness=0, borderwidth=0
        )
        self.home_scrollbar = ttk.Scrollbar(
            self.home_shell, orient="vertical", command=self.home_canvas.yview
        )
        self.home_canvas.configure(yscrollcommand=self.home_scrollbar.set)
        self.home_scrollbar.pack(side="right", fill="y")
        self.home_canvas.pack(side="left", fill="both", expand=True)
        self.home = ttk.Frame(self.home_canvas, padding=(28, 8, 28, 18))
        self._home_canvas_window = self.home_canvas.create_window(
            (0, 0), window=self.home, anchor="nw"
        )
        self.home.bind("<Configure>", self._update_home_scrollregion)
        self.home_canvas.bind("<Configure>", self._resize_home_canvas_window)
        self.root.bind_all("<MouseWheel>", self._on_home_mousewheel, add="+")
        self.root.bind_all("<Button-4>", self._on_home_mousewheel, add="+")
        self.root.bind_all("<Button-5>", self._on_home_mousewheel, add="+")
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
            text="ایده‌پردازی، تولید، بازبینی و آماده‌سازی محتوای کانال؛ تصمیم نهایی انتشار با توست.",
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
            text="چرخه کامل شامل تحلیل، تحقیق، انتخاب موضوع، تولید پیش‌نویس و آماده‌سازی انتشار است. با API مدل اجرا خودکارتر است؛ بدون API مسیر ChatGPT نیازمند ارسال و ثبت دستی پاسخ است.",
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
            scope_row, text="شروع چرخه کامل محتوا",
            command=self.start_content_cycle, style="Accent.TButton",
        ).pack(side="right", padx=6)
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
        ttk.Label(create, text="خروجی تا پیش از تأیید شما پیش‌نویس باقی می‌ماند.",
                  style="PanelMuted.TLabel", justify="right", wraplength=300).pack(anchor="e")

        calendar = ttk.Frame(actions, style="Panel.TFrame", padding=16)
        calendar.grid(row=0, column=1, sticky="nsew", padx=6)
        ttk.Label(calendar, text="۲. تقویم و برنامه انتشار", style="PanelSection.TLabel").pack(anchor="e")
        ttk.Label(calendar, text="پیشنهاد موضوعات روزانه و هفتگی، زمان‌بندی پیشنهادی و صف محتوای آماده.",
                  style="PanelMuted.TLabel", justify="right", wraplength=300).pack(anchor="e", fill="x", pady=(8, 4))
        ttk.Label(calendar, text="انتشار بیرونی فقط پس از اتصال واقعی و تأیید دقیق فعال می‌شود.",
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
        ttk.Label(connect_panel, text="اتصال و انتشار کانال از طریق API ایتایار", style="PanelSection.TLabel").pack(anchor="e")
        ttk.Label(
            connect_panel,
            text="ارسال فوری و زمان‌بندی‌شده پست‌ها از طریق API ایتایار انجام می‌شود و برای انتشار به Firefox یا وب ایتا نیاز نیست. "
                 "یک‌بار توکن و نام کاربری عمومی کانال را در تنظیمات ثبت و آزمون کن. اتصال Firefox اختیاری است و فقط برای مشاهده وضعیت صفحه/عنوان کانال استفاده می‌شود؛ "
                 "پیام خصوصی یا متن گفتگوها خوانده نمی‌شود.",
            style="PanelMuted.TLabel", justify="right", wraplength=1080,
        ).pack(anchor="e", fill="x", pady=(5, 10))
        connect_actions = ttk.Frame(connect_panel, style="Panel.TFrame")
        connect_actions.pack(fill="x")
        ttk.Button(
            connect_actions, text="تنظیم توکن و نام کاربری عمومی کانال",
            command=self.show_ai_settings, style="Accent.TButton",
        ).pack(side="right", padx=4)
        ttk.Button(
            connect_actions, text="آزمون اتصال API (بدون ارسال)",
            command=self.test_eitaayar_connection,
        ).pack(side="right", padx=4)
        ttk.Button(
            connect_actions, text="بازکردن Firefox اختیاری",
            command=self.start_eitaa_automation,
        ).pack(side="right", padx=4)
        ttk.Button(
            connect_actions, text="بررسی صفحه بازشده (اختیاری)",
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
            connect_panel, text="Firefox اختیاری: هنوز صفحه ایتا بررسی نشده است؛ برای اتصال API و انتشار لازم نیست.",
            style="PanelMuted.TLabel", justify="right", wraplength=1080,
        )
        self.home_channel_connection_status.pack(anchor="e", fill="x", pady=(10, 0))
        self.home_eitaayar_status = ttk.Label(
            connect_panel,
            text="API ایتایار: " + (
                "توکن ثبت شده است؛ آزمون اتصال لازم است."
                if self.eitaayar_token_store.path.is_file()
                else "توکن ثبت نشده است."
            ),
            style="PanelMuted.TLabel", justify="right", wraplength=1080,
        )
        self.home_eitaayar_status.pack(anchor="e", fill="x", pady=(4, 0))

        status = ttk.Frame(self.home, style="Panel.TFrame", padding=12)
        status.pack(fill="x", pady=(0, 12))
        self.mission_status = ttk.Label(
            status,
            text="وضعیت: آماده مدیریت محتوای کانال؛ اتصال هوش مصنوعی باید جداگانه آزموده شود.",
            style="PanelMuted.TLabel", justify="right", wraplength=1080,
        )
        self.mission_status.pack(anchor="e", fill="x")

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
        ttk.Button(footer, text="تنظیم اتصال هوش مصنوعی", command=self.show_ai_settings).pack(side="left")

    def _update_home_scrollregion(self, _event=None):
        self.home_canvas.configure(scrollregion=self.home_canvas.bbox("all"))

    def _resize_home_canvas_window(self, event):
        self.home_canvas.itemconfigure(self._home_canvas_window, width=event.width)

    def _on_home_mousewheel(self, event):
        if not self.home_shell.winfo_ismapped():
            return
        try:
            if event.widget.winfo_toplevel() is not self.root:
                return
        except (AttributeError, tk.TclError):
            return
        if getattr(event, "num", None) == 4:
            self.home_canvas.yview_scroll(-3, "units")
        elif getattr(event, "num", None) == 5:
            self.home_canvas.yview_scroll(3, "units")
        elif getattr(event, "delta", 0):
            self.home_canvas.yview_scroll(int(-event.delta / 120), "units")

    def _open_local_file(
        self, path: str | Path, *, expected_sha256: str = "",
        expected_size: int | None = None, parent=None,
    ) -> bool:
        try:
            target = Path(path).expanduser().resolve(strict=True)
            if not target.is_file():
                raise OSError("فایل رسانه معتبر نیست.")
            digest = hashlib.sha256()
            size = 0
            with target.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    size += len(chunk)
                    digest.update(chunk)
            if expected_size is not None and size != expected_size:
                raise OSError("اندازه فایل با نسخه ثبت‌شده مطابقت ندارد.")
            if expected_sha256 and digest.hexdigest() != expected_sha256:
                raise OSError("هش فایل با نسخه تأییدشده مطابقت ندارد؛ فایل باز نشد.")
            startfile = getattr(os, "startfile", None)
            if startfile is not None:
                startfile(str(target))
            else:
                webbrowser.open(target.as_uri())
            return True
        except (OSError, ValueError) as exc:
            messagebox.showerror(
                "بازکردن رسانه ناموفق بود", str(exc), parent=parent or self.root
            )
            return False

    def show_ai_settings(self):
        self.home_shell.pack_forget()
        self.ai_tab.pack(fill="both", expand=True)

    def show_home(self):
        self.ai_tab.pack_forget()
        self.home_shell.pack(fill="both", expand=True)

    def start_selected_mission(self):
        if self._start_running:
            return
        # Fail closed to an in-scope channel task; never fall back to the legacy business scope.
        scope = self._scope_by_label.get(
            self.scope_choice.get(), "channel_management"
        )
        self._start_running = True
        self.start_button.configure(state="disabled")
        try:
            active = next(
                (
                    item for item in self.missions.list_runs()
                    if item["scope"] in {
                        "channel_management", "channel_content", "marketing", "market_research"
                    }
                    and (
                        item["status"] not in {"completed", "failed", "cancelled"}
                        or item["id"] in self._api_mission_running
                        or item["id"] in self._research_running
                    )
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
                    self.mission_status.configure(
                        text="این حوزه از قبل مأموریتی در انتظار بازگشت پاسخ دارد؛ همان مورد انتخاب شد و مأموریت تازه ساخته نشد."
                    )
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
            self.start_button.configure(state="normal")


    def _collect_public_research_before_approval(self, mission_id: str, *, for_groq: bool = True) -> None:
        """Collect visible public search snippets off the UI thread before consent preview."""
        if mission_id in self._research_running:
            return
        self._research_running.add(mission_id)
        self.mission_status.configure(
            text="در حال آماده‌سازی Firefox اختصاصی و گردآوری منابع عمومی مرتبط با موضوع و مخاطب کانال؛ هنوز داده‌ای به هوش مصنوعی ارسال نشده است…"
        )

        def worker():
            sources = []
            pages = []
            error = None
            try:
                if not self.browser.open_public_research():
                    raise ResearchError(self.browser.last_error or "Firefox اختصاصی باز نشد.")
                mission = self.missions.get(mission_id)
                if mission is None:
                    raise ResearchError("مأموریت برای تحقیق عمومی پیدا نشد.")
                queries = build_channel_research_queries(
                    self.operations.get_channel_profile(), scope=mission["scope"]
                )
                deadline = time.monotonic() + 20
                last_error = None
                while time.monotonic() < deadline:
                    client = MarionetteClient(timeout=12.0)
                    try:
                        with client:
                            sources = collect_market_research(client, queries=queries)
                            pages = collect_market_pages(client, sources, limit=3)
                        break
                    except EitaaConnectionError as exc:
                        last_error = exc
                        time.sleep(1)
                else:
                    raise ResearchError(
                        "اتصال کنترل‌شده Firefox برقرار نشد؛ "
                        + (str(last_error) if last_error else "مهلت اتصال پایان یافت.")
                    )
            except Exception as exc:
                error = str(exc)
                sources = []

            def finish_collection():
                self._research_running.discard(mission_id)
                count, save_error = persist_research_results(self.missions, mission_id, sources, pages)
                if save_error:
                    self.mission_status.configure(
                        text="ثبت امن منابع تحقیق ناموفق بود؛ اجرای AI برای جلوگیری از استفاده از داده قدیمی متوقف شد."
                    )
                    messagebox.showerror(
                        "ثبت منابع ناموفق بود",
                        f"{save_error}\\n\\nبرای جلوگیری از ارسال منابع قدیمی یا ناقص به Groq، این مأموریت اجرا نشد.",
                        parent=self.root,
                    )
                    return
                if error:
                    self.mission_status.configure(
                        text="تحقیق عمومی مرتبط با کانال کامل نشد؛ منابع قبلی پاک شدند و مدل باید کمبود شواهد را صریح اعلام کند."
                    )
                    messagebox.showwarning(
                        "تحقیق بازار در دسترس نیست",
                        f"{error}\\n\\nمأموریت بدون منبع زنده و با اعلام صریح کمبود شواهد ادامه می‌یابد.",
                        parent=self.root,
                    )
                else:
                    self.mission_status.configure(
                        text=f"{count} سرنخ مرتبط و {len(pages)} متن صفحه عمومی ثبت شد؛ منابع به‌عنوان شواهد تأییدنشده به مسیر هوش مصنوعی داده می‌شوند."
                    )
                if for_groq:
                    self.execute_selected_mission_with_groq(mission_id, _research_ready=True)
                else:
                    self._dispatch_mission(mission_id)

            try:
                self.root.after(0, finish_collection)
            except tk.TclError:
                self._research_running.discard(mission_id)

        threading.Thread(target=worker, daemon=True).start()

    def execute_selected_mission_with_groq(self, mission_id: str | None = None, _research_ready: bool = False):
        selected = self.mission_tree.selection()
        if mission_id is None and not selected:
            messagebox.showinfo("انتخاب مأموریت", "ابتدا یک مأموریت در انتظار اجرا را انتخاب کن.", parent=self.root)
            return
        mission_id = mission_id or selected[0]
        mission = self.missions.get(mission_id)
        if not mission or mission["status"] != "waiting_for_executor":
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

        # The owner reviews the complete mission scope and multi-stage data flow.
        review = tk.Toplevel(self.root)
        review.title("بازبینی دامنه اجرای چندمرحله‌ای با Groq")
        review.geometry("900x720")
        review.minsize(680, 520)
        review.configure(bg=BG)
        review.transient(self.root)
        review.grab_set()
        ttk.Label(
            review, text="دامنه مأموریت و جریان داده در اجرای چندمرحله‌ای",
            style="Title.TLabel",
        ).pack(anchor="e", padx=18, pady=(16, 6))
        ttk.Label(
            review,
            text="این صفحه دامنه مأموریت و مجوز اجرای تمام مراحل را نشان می‌دهد. هر مرحله به‌صورت درخواست جداگانه به Groq می‌رود و خروجی تولیدشده هر مرحله، زمینه مرحله بعد می‌شود. هیچ پیوستی یا داده‌ای از صندوق پیام و حساب‌های محلی خوانده نمی‌شود. اگر شرح مأموریت شامل اطلاعات خصوصی یا محرمانه است، انصراف بده.",
            style="Muted.TLabel", justify="right", wraplength=850,
        ).pack(anchor="e", padx=18, pady=(0, 8))
        body = ttk.Frame(review)
        body.pack(fill="both", expand=True, padx=18, pady=6)
        scrollbar = ttk.Scrollbar(body)
        scrollbar.pack(side="right", fill="y")
        payload_view = tk.Text(
            body, wrap="word", bg=PANEL, fg=TEXT, relief="solid", bd=1,
            padx=12, pady=10, font=("Segoe UI", 10),
            yscrollcommand=scrollbar.set,
        )
        payload_view.pack(side="left", fill="both", expand=True)
        scrollbar.configure(command=payload_view.yview)
        payload_view.insert("1.0", approval_manifest)
        payload_view.configure(state="disabled")
        ttk.Label(
            review, text=f"SHA-256 دامنه بازبینی‌شده: {manifest_digest}",
            style="Muted.TLabel",
        ).pack(anchor="e", padx=18, pady=(4, 8))

        controls = ttk.Frame(review)
        controls.pack(fill="x", padx=18, pady=(0, 16))
        ttk.Button(controls, text="انصراف", command=review.destroy).pack(side="right", padx=4)

        def confirm_and_run():
            review.destroy()
            self._api_mission_running.add(mission_id)
            self.mission_status.configure(text="دامنه اجرای چندمرحله‌ای تأیید شد؛ مراحل در حال اجرا هستند…")

            def worker():
                try:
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

                    result = self.mission_executor.execute(
                        mission_id,
                        approved_scope_sha256=manifest_digest,
                        progress_callback=report_stage,
                    )
                    error = None
                except Exception as exc:
                    result = None
                    error = str(exc)

                def finish():
                    self._api_mission_running.discard(mission_id)
                    self.refresh_missions()
                    self.refresh()
                    if error:
                        self.mission_status.configure(text=f"اجرای API انجام نشد: {error}")
                        messagebox.showwarning("اجرای مأموریت متوقف شد", error, parent=self.root)
                    else:
                        draft_id = None
                        if mission["scope"] in {"channel_management", "channel_content"}:
                            try:
                                draft_id = self._save_delivery_to_content_library(mission_id, result)
                                draft_note = f"\n\nشناسه پیش‌نویس کتابخانه محتوا: {draft_id}"
                            except (OperationsError, OSError, KeyError, ValueError) as exc:
                                draft_note = f"\n\nاستخراج پیش‌نویس ساختاریافته انجام نشد: {exc}"
                        else:
                            draft_note = "\n\nاین خروجی گزارش تحلیلی است؛ به‌عنوان پست قابل انتشار وارد کتابخانه نشد."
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
                        if draft_id:
                            self.open_content_library(draft_id)
                try:
                    self.root.after(0, finish)
                except tk.TclError:
                    pass

            threading.Thread(target=worker, daemon=True).start()

        ttk.Button(
            controls, text="تأیید اجرای همه مراحل این مأموریت با Groq",
            command=confirm_and_run, style="Accent.TButton",
        ).pack(side="left", padx=4)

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

    def _dispatch_mission(self, mission_id: str) -> bool:
        """Prepare one channel-content mission for manual execution in the selected free web AI."""
        mission = self.missions.get(mission_id)
        if not mission or mission["scope"] not in {
            "channel_management", "channel_content", "marketing", "market_research"
        }:
            messagebox.showwarning(
                "مأموریت خارج از دامنه",
                "فقط مأموریت‌های مرتبط با محتوای کانال در این دستیار اجرا می‌شوند.",
                parent=self.root,
            )
            return False
        try:
            prompt = self.web_handoff.prepare(mission_id, self.ai_provider_id)
            self.root.clipboard_clear()
            self.root.clipboard_append(prompt)
            self.root.update()
        except Exception as exc:
            messagebox.showerror("آماده‌سازی هوش مصنوعی ناموفق بود", str(exc), parent=self.root)
            return False
        if self.mission_tree.exists(mission_id):
            self.mission_tree.selection_set(mission_id)
            self.mission_tree.focus(mission_id)
            self.show_mission_detail()
        if not self.open_browser(AI_WEB_PROVIDERS[self.ai_provider_id]["url"]):
            self.mission_status.configure(
                text="پرامپت آماده و کپی شد؛ Firefox باز نشد. می‌توانی آن را در مرورگر دلخواه خودت اجرا کنی."
            )
            messagebox.showwarning(
                "Firefox در دسترس نیست؛ پرامپت آماده است",
                "پرامپت کامل مأموریت در حافظه موقت کپی شده است. Firefox باز نشد؛ "
                "ChatGPT را در مرورگر دلخواه خودت باز کن و Ctrl+V بزن. "
                "پس از دریافت پاسخ، آن را در ویترین ثبت کن. هیچ ارسال خودکاری انجام نشده است.",
                parent=self.root,
            )
            return True
        messagebox.showinfo(
            "پرامپت آماده است",
            f"پرامپت مأموریت برای {AI_WEB_PROVIDERS[self.ai_provider_id]['label']} در حافظه موقت کپی شد و صفحه در نمایه ثابت Firefox باز شد.\n\n"
            "۱) در سایت بازشده Ctrl+V را بزن و پیام را خودت ارسال کن.\n"
            "۲) پس از دریافت پاسخ کامل، پاسخ را کپی کن.\n"
            "۳) به ویترین برگرد و «ثبت پاسخ هوش مصنوعی» را بزن.\n\n"
            "ویترین هیچ سایت خارجی را خودکار کنترل یا از آن پاسخ استخراج نمی‌کند.",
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
            draft_id = None
            if mission["scope"] in {"channel_management", "channel_content"}:
                try:
                    draft_id = self._save_delivery_to_content_library(mission_id, result)
                    draft_note = f"\n\nشناسه پیش‌نویس کتابخانه محتوا: {draft_id}"
                except (OperationsError, OSError, KeyError, ValueError) as exc:
                    draft_note = f"\n\nاستخراج پیش‌نویس ساختاریافته انجام نشد: {exc}"
            else:
                draft_note = "\n\nاین خروجی گزارش تحلیلی است؛ به‌عنوان پست قابل انتشار وارد کتابخانه نشد."
            window.destroy()
            self.refresh_missions()
            self.refresh()
            self.mission_status.configure(text="پاسخ سرویس وب ثبت شد؛ پیش‌نویس فقط در صورت معتبر بودن ساختار و تمامیت خروجی به کتابخانه وارد شد.")
            messagebox.showinfo(
                "خروجی ثبت شد",
                f"فایل تحویل ذخیره شد:\n{result['artifact_path']}\n\nSHA-256: {result['artifact_sha256']}"
                + draft_note,
                parent=self.root,
            )
            if draft_id:
                self.open_content_library(draft_id)
            next_mission = next(
                (item for item in reversed(self.missions.list_runs())
                 if item["scope"] in {
                     "channel_management", "channel_content", "marketing", "market_research"
                 } and item["status"] == "waiting_for_executor"),
                None,
            )
            if next_mission:
                self._dispatch_mission(next_mission["id"])
        ttk.Button(window, text="ثبت و تحویل خروجی", command=save_response,
                   style="Accent.TButton").pack(anchor="e", padx=18, pady=(6, 18))

    def open_public_channel_overview(self, *, auto_start: bool = False):
        profile = self.operations.get_channel_profile()
        username = profile.get("public_channel_username", "").strip()
        if not username:
            messagebox.showinfo(
                "نام کاربری عمومی کانال لازم است",
                "اگر کانال عمومی است، نام کاربری عمومی آن را یک‌بار در «مشخصات کانال» ثبت کن. "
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
                self._show_public_channel_snapshot(snapshot, auto_start=auto_start)

            try:
                self.root.after(0, finish)
            except tk.TclError:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def start_content_cycle(self):
        profile = self.operations.get_channel_profile()
        username = profile.get("public_channel_username", "").strip()
        if username:
            self.open_public_channel_overview(auto_start=True)
            return
        self.home_channel_connection_status.configure(
            text="شناسه عمومی ثبت نشده؛ چرخه محتوا بر اساس مشخصات کانال و تحقیق عمومی شروع می‌شود."
        )
        self._create_channel_topic_mission_from_snapshot(None)

    def _create_channel_topic_mission_from_snapshot(self, snapshot=None, parent=None):
        parent = parent or self.root
        active = next(
            (
                item for item in self.missions.list_runs()
                if item["scope"] in {
                    "channel_management", "channel_content", "marketing", "market_research"
                }
                and (
                    item["status"] not in {"completed", "failed", "cancelled"}
                    or item["id"] in self._api_mission_running
                )
            ),
            None,
        )
        if active:
            messagebox.showwarning(
                "مأموریت فعال وجود دارد",
                "یک مأموریت محتوایی هنوز ناتمام است؛ ابتدا همان مأموریت را تکمیل کن تا چرخه‌ها با هم تداخل نکنند.",
                parent=parent,
            )
            return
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
            messagebox.showerror("چرخه محتوا شروع نشد", str(exc), parent=parent)
            return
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
        if snapshot and parent is not self.root:
            parent.destroy()
        self.mission_status.configure(
            text="چرخه خودکار محتوا شروع شد؛ تحلیل، تحقیق، انتخاب موضوع و ساخت پیش‌نویس در حال انجام است."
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
            text=f"عملکرد موضوعی: {topic_summary}    |    ستون‌های کم‌پوشش: {uncovered}",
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
                    if item["scope"] in {
                        "channel_management", "channel_content", "marketing", "market_research"
                    }
                    and (
                        item["status"] not in {"completed", "failed", "cancelled"}
                        or item["id"] in self._api_mission_running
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
            if not messagebox.askyesno(
                "تولید محتوای تازه",
                f"از پست عمومی شماره {post.post_id} ایده بگیریم و یک محتوای تازه برای کانال بسازیم؟\n\n"
                "متن اصلی فقط منبع الهام خواهد بود؛ هیچ پستی منتشر نمی‌شود.",
                parent=window,
            ):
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

        actions = ttk.Frame(window)
        actions.pack(fill="x", padx=18, pady=(0, 14))

        def create_performance_topic_mission():
            self._create_channel_topic_mission_from_snapshot(snapshot, parent=window)


        ttk.Button(
            actions, text="تحلیل عملکرد و انتخاب موضوعات بعدی",
            command=create_performance_topic_mission, style="Accent.TButton",
        ).pack(side="right", padx=4)
        ttk.Button(
            actions, text="ایده‌گیری از پست انتخاب‌شده",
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
            ("public_channel_username", "شناسه عمومی کانال در ایتا (اختیاری؛ فقط نام کاربری مانند vitrin_channel)", 2),
            ("audience", "مخاطبان هدف و نیازهای آن‌ها", 4),
            ("brand_voice", "لحن و شخصیت برند؛ چه‌طور بنویسیم؟", 4),
            ("content_pillars", "ستون‌ها و موضوعات اصلی محتوا", 4),
            ("forbidden_topics", "موضوعات، ادعاها و عبارت‌های ممنوع", 3),
            ("default_cta", "فراخوان اقدام پیش‌فرض", 2),
            ("format_preferences", "قالب‌ها، طول و ترجیحات انتشار", 3),
        ]
        editors = {}
        body = ttk.Frame(window)
        body.pack(fill="both", expand=True, padx=18, pady=6)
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
                key: editor.get("1.0", "end").strip()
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
        """Import a verified mission artifact into the local content draft library."""
        artifact_path = Path(result["artifact_path"])
        payload = artifact_path.read_bytes()
        actual_hash = hashlib.sha256(payload).hexdigest()
        if not result.get("artifact_sha256") or actual_hash != result["artifact_sha256"]:
            raise OperationsError("تمامیت فایل تحویل تأیید نشد؛ پیش‌نویس محتوا ساخته نشد.")
        try:
            body = payload.decode("utf-8")
        except UnicodeError as exc:
            raise OperationsError("فایل تحویل متن UTF-8 معتبر نیست.") from exc
        mission = self.missions.get(mission_id)
        if not mission or mission["scope"] not in {"channel_management", "channel_content"}:
            raise OperationsError(
                "فقط پیش‌نویس ساختاریافته مأموریت تولید/مدیریت محتوای کانال به کتابخانه انتشار وارد می‌شود."
            )
        draft_title = mission["title"]
        if mission["scope"] in {"channel_management", "channel_content"}:
            # The aggregate delivery is a convenience report, never the source of
            # publishable copy. Require a complete ordered stage manifest and import
            # only the final generation-stage artifact after verifying its digest.
            stage_results = result.get("stages")
            expected_stage_count = result.get("stage_count")
            if (
                not isinstance(stage_results, list)
                or not stage_results
                or type(expected_stage_count) is not int
                or expected_stage_count != len(stage_results)
                or expected_stage_count != len(mission.get("plan") or [])
                or any(
                    not isinstance(stage, dict)
                    or stage.get("stage") != index + 1
                    or stage.get("title") != mission["plan"][index]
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
                or final_stage.get("title") != mission["plan"][-1]
            ):
                raise OperationsError(
                    "مرحله نهایی تولید محتوا با برنامه مصوب مأموریت تطبیق ندارد."
                )
            quality_gate = final_stage.get("quality_gate")
            if not isinstance(quality_gate, dict) or quality_gate.get("status") not in {
                "passed", "review_required"
            }:
                raise OperationsError(
                    "دروازه کنترل ایستای مرحله نهایی تأیید نشده؛ پیش‌نویس وارد کتابخانه نشد."
                )
            try:
                stage_path = Path(final_stage["artifact_path"])
                stage_payload = stage_path.read_bytes()
                stage_digest = hashlib.sha256(stage_payload).hexdigest()
            except (KeyError, TypeError, OSError) as exc:
                raise OperationsError("خروجی مرحله نهایی برای استخراج پیش‌نویس پیدا نشد.") from exc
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
            selected = extract_selected_topic_draft(draft_source)
            draft_title = selected["title"]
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
        sources = [f"mission://{mission_id}"]
        try:
            sources.extend(item["url"] for item in self.missions.list_research_sources(mission_id))
            sources.extend(item["url"] for item in self.missions.list_research_pages(mission_id))
        except Exception as exc:
            raise OperationsError(
                "خواندن شواهد تحقیق ثبت‌شده ناموفق بود؛ پیش‌نویس بدون امکان ردیابی منابع وارد کتابخانه نمی‌شود."
            ) from exc
        for line in mission.get("brief", "").splitlines():
            if line.startswith("منبع عمومی ایتا:"):
                source_url = line.split(":", 1)[1].strip()
                if source_url.startswith("https://eitaa.com/"):
                    sources.append(source_url)
        if mission["scope"] in {"channel_management", "channel_content"}:
            known_sources = set(sources)
            unverified_sources = [
                url for url in selected["source_urls"] if url not in known_sources
            ]
            if unverified_sources:
                raise OperationsError(
                    "پیش‌نویس به منبعی ارجاع داده که در شواهد ثبت‌شده این مأموریت وجود ندارد؛ "
                    "برای جلوگیری از ثبت منبع ساختگی، ورود به کتابخانه متوقف شد."
                )
            # URLs embedded in the publishable copy must obey the same evidence
            # boundary as the structured source_urls field; otherwise the model
            # could bypass source validation by placing an invented link in body.
            verified_http_sources = set(extract_urls("\n".join(sources)))
            embedded_urls = extract_urls(draft_title + "\n" + body)
            unverified_embedded_urls = [
                url for url in embedded_urls if url not in verified_http_sources
            ]
            if unverified_embedded_urls:
                raise OperationsError(
                    "متن قابل انتشار شامل نشانی اینترنتی خارج از شواهد ثبت‌شده مأموریت است؛ "
                    "برای جلوگیری از انتشار پیوند ساختگی، ورود به کتابخانه متوقف شد."
                )
            sources.extend(selected["source_urls"])
        return self.operations.create_content_draft(
            title=draft_title, body=body, channel="eitaa",
            sources=list(dict.fromkeys(sources)),
        )

    def open_content_library(self, select_id: str | None = None):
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
            text="خروجی مأموریت‌ها پس از بررسی هش فایل به‌صورت پیش‌نویس محلی ذخیره می‌شود. ویرایش، تاریخچه نسخه و چک‌لیست QA ثبت می‌شود. انتشار فوری و زمان‌بندی‌شده از طریق API ایتایار فقط پس از QA و تأیید صریح متن و مقصد انجام می‌شود.",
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
        qa_labels = {
            "sources_and_claims_verified": "منابع و ادعاها بررسی شده‌اند",
            "facts_and_numbers_checked": "واقعیت‌ها و اعداد بررسی شده‌اند",
            "media_and_font_rights_cleared": "حقوق رسانه و قلم بررسی شده است",
            "privacy_and_consent_checked": "حریم خصوصی و رضایت رعایت شده است",
            "brand_voice_checked": "لحن برند رعایت شده است",
            "proofread_and_formatted": "متن و قالب‌بندی بازبینی شده است",
            "platform_policy_checked": "سیاست‌های پلتفرم بررسی شده‌اند",
        }

        def refresh_tree(select_id=None):
            for item in tree.get_children():
                tree.delete(item)
            labels = {"draft": "پیش‌نویس", "needs_review": "نیازمند بازبینی",
                      "passed": "QA موفق", "blocked": "مسدود"}
            for item in self.operations.list_content_drafts():
                tree.insert(
                    "", "end", iid=item["id"], text=item["title"],
                    values=(labels.get(item["qa_status"], item["qa_status"]),
                            item["updated_at"][:16]),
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
            except (OperationsError, OSError) as exc:
                messagebox.showerror("افزودن رسانه", str(exc), parent=window)

        def open_selected_media():
            selected = asset_tree.selection()
            if not selected or not selected_id["value"]:
                messagebox.showinfo("انتخاب رسانه", "ابتدا رسانه موردنظر را انتخاب کن.", parent=window)
                return
            asset = next(
                (item for item in self.operations.list_content_assets(selected_id["value"])
                 if item["id"] == selected[0]),
                None,
            )
            if not asset:
                messagebox.showerror("رسانه پیدا نشد", "رسانه انتخاب‌شده دیگر وجود ندارد.", parent=window)
                return
            self._open_local_file(
                asset["stored_path"], expected_sha256=asset["sha256"],
                expected_size=asset["size_bytes"], parent=window,
            )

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
            except OperationsError as exc:
                messagebox.showerror("حذف رسانه", str(exc), parent=window)

        def new_draft():
            selected_id["value"] = None
            tree.selection_remove(tree.selection())
            title_var.set("")
            sources_var.set("")
            editor.delete("1.0", "end")
            refresh_assets(None)

        def save_draft():
            title = title_var.get().strip()
            content = editor.get("1.0", "end").strip()
            sources = [part.strip() for part in sources_var.get().split(",") if part.strip()]
            try:
                if selected_id["value"]:
                    existing = self.operations.get_content_draft(selected_id["value"])
                    if not existing:
                        raise OperationsError("پیش‌نویس انتخاب‌شده دیگر وجود ندارد.")
                    if (existing["title"], existing["body"], existing["sources"]) != (title, content, sources):
                        self.operations.update_content_draft(
                            selected_id["value"], title=title, body=content, sources=sources
                        )
                    draft_id = selected_id["value"]
                else:
                    draft_id = self.operations.create_content_draft(
                        title=title, body=content, channel="eitaa", sources=sources
                    )
                    selected_id["value"] = draft_id
                refresh_tree(draft_id)
                messagebox.showinfo("ذخیره شد", "پیش‌نویس در کتابخانه محلی ذخیره شد.", parent=window)
            except (OperationsError, OSError) as exc:
                messagebox.showerror("ذخیره پیش‌نویس", str(exc), parent=window)

        def run_qa():
            save_draft()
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
            save_draft()
            if not selected_id["value"]:
                return
            try:
                reviewed_snapshot = self.operations.content_publication_snapshot(
                    selected_id["value"]
                )
            except OperationsError as exc:
                messagebox.showerror("بازبینی محتوا", str(exc), parent=window)
                return
            draft = reviewed_snapshot["draft"]
            assets = reviewed_snapshot["assets"]
            expected_snapshot_sha256 = reviewed_snapshot["sha256"]
            if not draft or draft["qa_status"] != "passed":
                messagebox.showwarning(
                    "QA لازم است", "برای برنامه‌ریزی انتشار، ابتدا همه معیارهای QA باید تأیید شوند.",
                    parent=window,
                )
                return
            channel = self.store.get_setting("eitaayar_channel_id", "").strip()
            if not channel or not self.eitaayar_token_store.path.is_file():
                messagebox.showwarning(
                    "اتصال ایتایار آماده نیست",
                    "برای زمان‌بندی انتشار خودکار، توکن ایتایار و نام کاربری عمومی کانال را در تنظیمات ثبت کن.",
                    parent=window,
                )
                return
            try:
                channel = validate_eitaayar_channel_target(
                    channel, self.operations.get_channel_profile().get("public_channel_username", "")
                )
                if not draft["body"].strip() or len(draft["body"]) > 4000:
                    raise OperationsError("متن پست باید غیرخالی و حداکثر ۴۰۰۰ نویسه باشد.")
                token = self.eitaayar_token_store.load()
                EitaaYarClient(token)  # Validate the stored token before creating a schedule.
                if len(assets) > 1:
                    raise OperationsError("زمان‌بندی فعلاً فقط یک رسانه برای هر پست پشتیبانی می‌کند.")
                if assets and len(draft["body"]) > 1000:
                    raise OperationsError("زیرنویس رسانه باید حداکثر ۱۰۰۰ نویسه باشد.")
                if not all(self.operations.verify_content_asset(asset) for asset in assets):
                    raise OperationsError("هش رسانه تغییر کرده است؛ زمان‌بندی مسدود شد.")
            except (OperationsError, EitaaYarError) as exc:
                messagebox.showerror("آماده‌سازی زمان‌بندی", str(exc), parent=window)
                return

            dialog = tk.Toplevel(window)
            dialog.title("زمان‌بندی انتشار کانال")
            dialog.geometry("480x310")
            dialog.transient(window)
            dialog.grab_set()
            ttk.Label(dialog, text="برنامه‌ریزی انتشار خودکار", style="Title.TLabel").pack(
                anchor="e", padx=16, pady=(14, 8)
            )
            from datetime import timedelta
            default_date = (datetime.now().astimezone() + timedelta(days=1)).strftime("%Y-%m-%d")
            date_var = tk.StringVar(value=default_date)
            time_var = tk.StringVar(value="12:00")
            ttk.Label(dialog, text="تاریخ (سال-ماه-روز)", style="Section.TLabel").pack(anchor="e", padx=16)
            ttk.Entry(dialog, textvariable=date_var, justify="right").pack(fill="x", padx=16, pady=(4, 10))
            ttk.Label(dialog, text="ساعت محلی (۲۴ ساعته)", style="Section.TLabel").pack(anchor="e", padx=16)
            ttk.Entry(dialog, textvariable=time_var, justify="right").pack(fill="x", padx=16, pady=(4, 10))
            ttk.Label(
                dialog,
                text="با تأیید نهایی، برنامه انتشار در صف سروری ایتایار ثبت می‌شود و ویترین لازم نیست باز بماند. "
                     "پس از ثبت، لغو یا ویرایش برنامه باید از پنل ایتایار انجام شود؛ ویترین API لغو برنامه سروری ندارد.",
                style="Muted.TLabel", wraplength=430, justify="right",
            ).pack(anchor="e", padx=16, pady=4)

            def submit_schedule():
                try:
                    # Interpret the requested wall-clock time in the machine's
                    # local timezone for that date (including its DST offset).
                    wall_time = datetime.strptime(
                        date_var.get().strip() + " " + time_var.get().strip(),
                        "%Y-%m-%d %H:%M",
                    )
                    local_time = wall_time.astimezone()
                    round_trip = datetime.fromtimestamp(
                        local_time.timestamp()
                    ).replace(tzinfo=None)
                    if round_trip != wall_time:
                        raise OperationsError(
                            "این ساعت محلی در تغییر ساعت تابستانی وجود ندارد؛ زمان دیگری انتخاب کن."
                        )
                    if local_time <= datetime.now().astimezone():
                        raise OperationsError("زمان انتشار باید در آینده باشد.")
                except (ValueError, OperationsError) as exc:
                    messagebox.showerror("زمان‌بندی نامعتبر", str(exc), parent=dialog)
                    return

                review = tk.Toplevel(dialog)
                review.title("بازبینی و تأیید انتشار زمان‌بندی‌شده")
                review.geometry("900x720")
                review.minsize(700, 550)
                review.transient(dialog)
                ttk.Label(
                    review, text=f"مقصد دقیق: ایتا / {channel}    |    زمان محلی: {local_time:%Y-%m-%d %H:%M}",
                    style="Section.TLabel", wraplength=850, justify="right",
                ).pack(anchor="e", padx=16, pady=(14, 8))
                ttk.Label(review, text=f"عنوان: {draft['title']}", style="Title.TLabel").pack(
                    anchor="e", padx=16, pady=4
                )
                preview = tk.Text(
                    review, wrap="word", height=18, bg=PANEL, fg=TEXT,
                    relief="solid", bd=1, padx=12, pady=10,
                    font=("Segoe UI", 10),
                )
                preview.pack(fill="both", expand=True, padx=16, pady=8)
                preview.insert("1.0", draft["body"])
                preview.configure(state="disabled")
                asset_note = (
                    "\n".join(
                        f"{asset['name']} — {asset['size_bytes']:,} بایت — SHA-256: {asset['sha256']}"
                        for asset in assets
                    ) if assets else "بدون پیوست"
                )
                ttk.Label(
                    review, text=f"رسانه: {asset_note}",
                    style="Muted.TLabel", wraplength=850, justify="right",
                ).pack(anchor="e", padx=16, pady=5)
                if assets:
                    ttk.Button(
                        review, text="بازکردن رسانه برای بازبینی",
                        command=lambda: self._open_local_file(
                            assets[0]["stored_path"],
                            expected_sha256=assets[0]["sha256"],
                            expected_size=assets[0]["size_bytes"], parent=review,
                        ),
                    ).pack(anchor="e", padx=16, pady=4)
                ttk.Label(
                    review,
                    text="تأیید این پنجره اجازه ثبت همین نسخه در صف سروری ایتایار برای مقصد و زمان نمایش‌داده‌شده است. "
                         "پس از ثبت، لغو یا ویرایش باید از پنل ایتایار انجام شود؛ درخواست مبهم خودکار تکرار نمی‌شود.",
                    style="Muted.TLabel", wraplength=850, justify="right",
                ).pack(anchor="e", padx=16, pady=5)

                def confirm_schedule():
                    try:
                        EitaaYarClient(token)
                        schedule_id = self.operations.plan_content_publication(
                            selected_id["value"], local_time.isoformat(timespec="minutes"),
                            owner_confirmed=True, destination=channel,
                            expected_snapshot_sha256=expected_snapshot_sha256,
                        )
                        if not self.operations.begin_scheduled_publication(schedule_id):
                            raise OperationsError("ثبت درخواست زمان‌بندی در وضعیت مورد انتظار ممکن نشد.")
                    except (ValueError, OperationsError, EitaaYarError, OSError) as exc:
                        messagebox.showerror("ثبت زمان‌بندی ناموفق بود", str(exc), parent=review)
                        return
                    review.destroy()
                    dialog.destroy()
                    self.mission_status.configure(
                        text=f"در حال ثبت زمان‌بندی «{draft['title']}» در سرور ایتایار؛ ارسال تکراری خودکار غیرفعال است."
                    )

                    def worker():
                        result = None
                        error = None
                        try:
                            client = EitaaYarClient(token)
                            api_date = int(local_time.timestamp())
                            if assets:
                                result = client.send_file(
                                    channel, Path(assets[0]["stored_path"]),
                                    caption=draft["body"], title=draft["title"], date=api_date,
                                    expected_sha256=assets[0]["sha256"],
                                    filename=assets[0]["name"],
                                )
                            else:
                                result = client.send_message(
                                    channel, draft["body"], title=draft["title"], date=api_date,
                                )
                            verify_eitaayar_destination(channel, result)
                        except Exception as exc:
                            error = str(exc)

                        def finish():
                            if error:
                                self.operations.fail_scheduled_publication(
                                    schedule_id, error, ambiguous=True
                                )
                                self.mission_status.configure(
                                    text="ثبت برنامه در ایتایار تأیید نشد یا نتیجه مبهم است؛ ارسال خودکار تکرار نمی‌شود."
                                )
                                messagebox.showwarning(
                                    "نتیجه زمان‌بندی قطعی نیست",
                                    f"{error}\n\nبرای جلوگیری از ثبت تکراری، درخواست دوباره ارسال نشد. "
                                    "صف زمان‌بندی ایتایار را دستی بررسی کن.",
                                    parent=window,
                                )
                            else:
                                self.operations.complete_remote_scheduled_publication(
                                    schedule_id, message_id=result.message_id,
                                    chat_id=result.chat_id, chat_username=result.chat_username,
                                )
                                self.mission_status.configure(
                                    text=f"زمان‌بندی «{draft['title']}» در صف سروری ایتایار ثبت شد."
                                )
                                messagebox.showinfo(
                                    "زمان‌بندی در ایتایار ثبت شد",
                                    f"درخواست زمان‌بندی پذیرفته شد. شناسه برنامه در ایتایار: {result.message_id or 'در پاسخ نبود'}\n"
                                    f"مقصد بازگشتی: {result.chat_username or result.chat_id}\n"
                                    f"زمان محلی انتشار: {local_time:%Y-%m-%d %H:%M}\n\n"
                                    "ویترین لازم نیست در موعد انتشار باز باشد. لغو یا ویرایش برنامه را از پنل ایتایار انجام بده.",
                                    parent=window,
                                )
                            open_content_calendar()

                        try:
                            self.root.after(0, finish)
                        except tk.TclError:
                            pass

                    threading.Thread(target=worker, daemon=True).start()

                actions = ttk.Frame(review)
                actions.pack(fill="x", padx=16, pady=12)
                ttk.Button(
                    actions, text="تأیید و ثبت در صف ایتایار",
                    command=confirm_schedule, style="Accent.TButton",
                ).pack(side="right", padx=4)
                ttk.Button(actions, text="بازگشت", command=review.destroy).pack(side="right", padx=4)
                review.grab_set()

            ttk.Button(dialog, text="بازبینی متن و مقصد", command=submit_schedule,
                       style="Accent.TButton").pack(pady=12)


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
                body_view.insert("1.0", item["body"])
                body_view.configure(state="disabled")
            tree_history.bind("<<TreeviewSelect>>", show_previous)
            first = tree_history.get_children()
            if first:
                tree_history.selection_set(first[0])
                show_previous()

        def open_content_calendar():
            calendar = tk.Toplevel(window)
            calendar.title("تقویم محتوای کانال")
            calendar.geometry("1050x560")
            calendar.transient(window)
            ttk.Label(calendar, text="تقویم و انتشار خودکار کانال", style="Title.TLabel").pack(
                anchor="e", padx=16, pady=(14, 8)
            )
            ttk.Label(
                calendar,
                text="زمان‌بندی‌های جدید در صف سروری ایتایار ثبت می‌شوند و نیاز به بازماندن ویترین ندارند. "
                     "برنامه‌های قدیمی با وضعیت محلی هنوز به بازبودن ویترین نیاز دارند. "
                     "لغو یا ویرایش برنامه‌های سروری از پنل ایتایار انجام می‌شود.",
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
            calendar_tree.heading("result", text="شناسه برنامه / پیام")
            calendar_tree.column("#0", width=300, anchor="e")
            calendar_tree.column("date", width=180, anchor="center")
            calendar_tree.column("state", width=150, anchor="center")
            calendar_tree.column("qa", width=90, anchor="center")
            calendar_tree.column("result", width=180, anchor="center")
            calendar_tree.pack(fill="both", expand=True, padx=16, pady=8)
            state_labels = {
                "internal": "فقط تقویم",
                "ready": "زمان‌بندی محلی قدیمی",
                "sending": "در حال ارسال",
                "published": "منتشر شد",
                "remote_scheduled": "در صف سروری ایتایار",
                "ambiguous": "نتیجه نامشخص",
                "failed": "متوقف",
                "expired": "منقضی",
            }
            for item in self.operations.list_content_calendar():
                calendar_tree.insert(
                    "", "end", iid=item["id"], text=item["title"],
                    values=(
                        item["scheduled_at"],
                        state_labels.get(item["publication_state"], item["publication_state"]),
                        item["qa_status"],
                        item["remote_schedule_id"] or item["published_message_id"] or "—",
                    ),
                )

            def cancel_selected():
                selected = calendar_tree.selection()
                if not selected:
                    return
                selected_item = self.operations.get_content_calendar_item(selected[0])
                if selected_item and selected_item["publication_state"] == "remote_scheduled":
                    messagebox.showwarning(
                        "لغو از پنل ایتایار",
                        "این برنامه در صف سروری ایتایار ثبت شده است. ویترین API لغو برنامه سروری ندارد؛ "
                        "برای لغو یا ویرایش، از پنل ایتایار اقدام کن.",
                        parent=calendar,
                    )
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

            def resolve_ambiguous_selected():
                selected = calendar_tree.selection()
                if not selected:
                    return
                item = self.operations.get_content_calendar_item(selected[0])
                if not item or item["publication_state"] != "ambiguous":
                    messagebox.showinfo(
                        "نیاز به بررسی نیست",
                        "فقط برنامه‌هایی که نتیجه API آن‌ها نامشخص است از این مسیر تعیین تکلیف می‌شوند.",
                        parent=calendar,
                    )
                    return
                found = messagebox.askyesno(
                    "بررسی صف ایتایار",
                    "پنل ایتایار را بازبینی کن. آیا همین برنامه را در صف زمان‌بندی ایتایار پیدا کردی؟\n\n"
                    "بله: برنامه در صف سرور ثبت شده و متن قفل می‌ماند.\n"
                    "خیر: در مرحله بعد باید نبود آن را نیز صریحاً تأیید کنی.",
                    parent=calendar,
                )
                if found:
                    remote_id = simpledialog.askstring(
                        "شناسه برنامه ایتایار",
                        "شناسه برنامه در پنل ایتایار (اختیاری):",
                        parent=calendar,
                    )
                    try:
                        self.operations.resolve_ambiguous_scheduled_publication(
                            selected[0], found_in_eitaayar=True,
                            owner_confirmed=True, remote_schedule_id=remote_id or "",
                        )
                    except OperationsError as exc:
                        messagebox.showerror("تعیین وضعیت ناموفق بود", str(exc), parent=calendar)
                        return
                else:
                    absent = messagebox.askyesno(
                        "تأیید نهایی نبود برنامه",
                        "آیا شخصاً صف ایتایار را بررسی کردی و مطمئنی این برنامه در سرور ثبت نشده است؟ "
                        "فقط در صورت اطمینان، ادامه بده؛ بعد از این تأیید امکان تلاش مجدد برای همین پیش‌نویس باز می‌شود.",
                        parent=calendar,
                    )
                    if not absent:
                        return
                    try:
                        self.operations.resolve_ambiguous_scheduled_publication(
                            selected[0], found_in_eitaayar=False, owner_confirmed=True,
                        )
                    except OperationsError as exc:
                        messagebox.showerror("تعیین وضعیت ناموفق بود", str(exc), parent=calendar)
                        return
                calendar.destroy()
                open_content_calendar()

            ttk.Button(
                calendar, text="تعیین تکلیف نتیجه نامشخص",
                command=resolve_ambiguous_selected,
            ).pack(anchor="e", padx=16, pady=(10, 4))

            def confirm_remote_cancel_selected():
                selected = calendar_tree.selection()
                if not selected:
                    return
                item = self.operations.get_content_calendar_item(selected[0])
                if not item or item["publication_state"] != "remote_scheduled":
                    messagebox.showinfo(
                        "برنامه سروری انتخاب نشده",
                        "فقط برنامه‌هایی که در صف سروری ایتایار ثبت شده‌اند از این مسیر لغو می‌شوند.",
                        parent=calendar,
                    )
                    return
                if not messagebox.askyesno(
                    "تأیید لغو در پنل ایتایار",
                    "آیا شخصاً وارد پنل ایتایار شدی و لغو همین برنامه را تأیید می‌کنی؟ "
                    "ویترین امکان لغو مستقیم برنامه سروری را ندارد.",
                    parent=calendar,
                ):
                    return
                try:
                    self.operations.confirm_remote_schedule_cancelled(
                        selected[0], owner_confirmed=True,
                    )
                except OperationsError as exc:
                    messagebox.showerror("ثبت لغو ناموفق بود", str(exc), parent=calendar)
                    return
                calendar.destroy()
                open_content_calendar()

            ttk.Button(
                calendar, text="ثبت لغو تأییدشده از پنل ایتایار",
                command=confirm_remote_cancel_selected,
            ).pack(anchor="e", padx=16, pady=4)
            ttk.Button(
                calendar, text="لغو برنامه انتخاب‌شده",
                command=cancel_selected,
            ).pack(anchor="e", padx=16, pady=(4, 10))


        ttk.Button(left, text="پیش‌نویس جدید", command=new_draft).pack(fill="x", pady=(8, 4))
        ttk.Button(left, text="تقویم محتوا", command=open_content_calendar).pack(fill="x", pady=4)
        ttk.Button(right, text="ذخیره پیش‌نویس", command=save_draft,
                   style="Accent.TButton").pack(anchor="e", pady=(4, 4))
        controls = ttk.Frame(right)
        controls.pack(fill="x", pady=4)
        ttk.Button(controls, text="کنترل کیفیت", command=run_qa).pack(side="right", padx=4)
        ttk.Button(controls, text="تاریخچه نسخه‌ها", command=show_revision_history).pack(side="right", padx=4)
        ttk.Button(controls, text="افزودن به تقویم", command=plan_schedule).pack(side="right", padx=4)
        ttk.Button(controls, text="افزودن رسانه", command=add_media).pack(side="right", padx=4)
        ttk.Button(controls, text="بازکردن رسانه", command=open_selected_media).pack(side="right", padx=4)
        ttk.Button(controls, text="حذف رسانه", command=remove_media).pack(side="right", padx=4)

        def request_channel_publication():
            save_draft()
            if not selected_id["value"]:
                return
            try:
                publication_snapshot = self.operations.content_publication_snapshot(selected_id["value"])
            except (OperationsError, OSError) as exc:
                messagebox.showerror("نسخه انتشار", str(exc), parent=window)
                return
            draft = publication_snapshot["draft"]
            assets = publication_snapshot["assets"]
            if not draft or draft["qa_status"] != "passed":
                messagebox.showwarning(
                    "کنترل کیفیت لازم است",
                    "برای ارسال به کانال، ابتدا همه موارد چک‌لیست QA را تأیید کن.",
                    parent=window,
                )
                return
            channel = self.store.get_setting("eitaayar_channel_id", "").strip()
            if not channel or not self.eitaayar_token_store.path.is_file():
                messagebox.showwarning(
                    "اتصال ایتایار آماده نیست",
                    "ابتدا در تنظیم هوش مصنوعی، توکن ایتایار و نام کاربری عمومی کانال را ذخیره و اتصال را آزمایش کن.",
                    parent=window,
                )
                return
            if not draft["body"].strip() or len(draft["body"]) > 4000:
                messagebox.showwarning(
                    "متن نامعتبر است",
                    "متن پست باید غیرخالی و حداکثر ۴۰۰۰ نویسه باشد.",
                    parent=window,
                )
                return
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
                token = self.eitaayar_token_store.load()
                EitaaYarClient(token)  # Validate the stored token format before asking for approval.
                channel = validate_eitaayar_channel_target(
                    channel, self.operations.get_channel_profile().get("public_channel_username", "")
                )
                approval_id = self.store.add_approval(
                    destination=f"eitaayar:{channel}",
                    message=draft["body"],
                    attachments=[asset["stored_path"] for asset in assets],
                    commit=False,
                )
                approved_snapshot = publication_snapshot["sha256"]
                self.store._event(
                    "eitaayar.content_approval_linked",
                    approval_id,
                    f"{selected_id['value']}:{approved_snapshot}",
                )
                self.store.db.commit()
            except Exception as exc:
                self.store.db.rollback()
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
        refresh_tree(select_id=select_id)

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
            self.mission_status.configure(text="پرامپت پروژه برای سرویس وب آماده شد؛ پاسخ را پس از اجرا در ویترین ثبت کن.")
        else:
            self.mission_status.configure(text="پروژه در صف امن باقی ماند؛ آماده‌سازی پرامپت انجام نشد.")
        return mission_id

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
        self._mission_cache = [item for item in self.missions.list_runs() if item["scope"] in {"channel_management", "channel_content", "marketing", "market_research"}]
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
            text="ویترین از همان نصب Firefox ویندوز استفاده می‌کند؛ نمایه‌ها فقط نشست و اطلاعات مرورگر را از هم جدا می‌کنند.\n"
                 "برای حفظ حریم خصوصی، پیشنهاد می‌شود یک نمایه مستقل به نام Vitrin-AI در Firefox خودتان داشته باشید.\n"
                 "ویترین هیچ Firefox دیگری نصب نمی‌کند و به کوکی‌ها، رمزها یا توکن‌های مرورگر دسترسی نمی‌گیرد.",
            justify="right", style="Muted.TLabel", wraplength=900
        ).pack(anchor="e", fill="x", pady=(0, 18))

        ttk.Label(
            self.connections,
            text="برای شروع، فقط روی «باز کردن ایتا وب» بزن. ویترین در صورت نیاز نمایه مستقل Vitrin-AI را خودش در Firefox نصب‌شده ایجاد می‌کند؛ لازم نیست وارد مدیر نمایه‌ها شوی یا تنظیم فنی انجام بدهی. ورود به حساب را فقط خودت در صفحه رسمی انجام بده.",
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
            text="در این نسخه، دکمه زیر فقط وب‌سایت ایتا را در Firefox باز می‌کند. اتصال خودکار به کانال، خواندن آمار و انتشار پست هنوز در این برنامه پیاده‌سازی و آزموده نشده است؛ بنابراین وضعیت اتصال به‌عنوان فعال نمایش داده نمی‌شود. ورود را فقط در صفحه رسمی ایتا انجام بده.",
            style="Muted.TLabel", justify="right", wraplength=900,
        ).pack(anchor="e", fill="x", pady=(6, 12))
        channel_actions = ttk.Frame(channel_card)
        channel_actions.pack(fill="x")
        ttk.Button(
            channel_actions, text="باز کردن ایتا وب",
            command=lambda: self.open_browser(EITAA_WEB), style="Accent.TButton",
        ).pack(side="right", padx=5)
        ttk.Button(
            channel_actions, text="تنظیم اتصال هوش مصنوعی",
            command=self.show_ai_settings,
        ).pack(side="right", padx=5)
        self.channel_connection_status = ttk.Label(
            channel_card, text="وضعیت ایتا: اتصال خودکار کانال در این نسخه فعال نیست.",
            style="Muted.TLabel", justify="right", wraplength=900,
        )
        self.channel_connection_status.pack(anchor="e", fill="x", pady=(10, 0))

    def start_eitaa_automation(self):
        """Launch the dedicated Firefox profile with Marionette, then verify the bridge."""
        if not self.browser.open_eitaa_automation():
            detail = self.browser.last_error or "Firefox نتوانست اجرا شود."
            self.home_channel_connection_status.configure(text=f"اتصال برقرار نشد: {detail}")
            messagebox.showerror("اتصال ایتا ناموفق بود", detail, parent=self.root)
            return
        self.home_channel_connection_status.configure(
            text="Firefox اختصاصی باز شد؛ در حال برقراری و آزمون کنترل‌گر محلی…"
        )
        self.root.after(500, lambda: self._verify_eitaa_channel_connection(attempt=0))

    def verify_eitaa_channel_connection(self):
        self._verify_eitaa_channel_connection(attempt=0)

    def _verify_eitaa_channel_connection(self, attempt: int = 0):
        """Verify Firefox's actual Marionette session and inspect only channel page chrome."""
        client = MarionetteClient(timeout=2.5)
        snapshot = None
        error = None
        try:
            client.connect()
            client.start_session()
            snapshot = inspect_eitaa_channel_page(client)
        except (EitaaConnectionError, EitaaPageError, OSError, ValueError) as exc:
            error = str(exc)
        finally:
            client.end_session()

        if error:
            if attempt < 18:
                self.home_channel_connection_status.configure(
                    text=f"در انتظار آماده‌شدن اتصال Firefox… ({attempt + 1}/19)"
                )
                self.root.after(
                    650, lambda: self._verify_eitaa_channel_connection(attempt=attempt + 1)
                )
                return
            self.home_channel_connection_status.configure(
                text="اتصال واقعی برقرار نشد: کنترل‌گر Firefox پاسخ نداد یا صفحه رسمی ایتا آماده نیست. "
                     + error
            )
            return

        if snapshot["login_required"]:
            detail = (
                "اتصال Firefox و کنترل‌گر محلی برقرار است؛ اما ورود به ایتا انجام نشده. "
                "در پنجره Firefox فقط خودت وارد حساب شو، سپس «بررسی اتصال و کانال» را بزن."
            )
        elif snapshot["channel_verified"]:
            detail = (
                f"کنترل‌گر متصل است و نشانه‌های صفحه کانال شناسایی شد: «{snapshot['channel_title']}». "
                "عنوان و مقصد را خودت با کانال موردنظر تطبیق بده. خواندن پیام‌ها و انتشار هنوز فعال نیست."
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
        self.home_channel_connection_status.configure(text="وضعیت: " + detail)

    def _refresh_firefox_profiles(self):
        profiles = self.browser.refresh_profiles()
        names = [profile.name for profile in profiles]
        self.profile_combo["values"] = names
        if self.browser.profile_name in names:
            self.profile_choice.set(self.browser.profile_name)
        elif PROFILE_NAME in names:
            self.profile_choice.set(PROFILE_NAME)
        elif names:
            self.profile_choice.set("")
        else:
            self.profile_choice.set("")
        if names:
            selected = self.profile_choice.get()
            details = next((p for p in profiles if p.name == selected), None)
            if details:
                self.profile_status.configure(
                    text=f"Firefox شناسایی شد. نمایه انتخابی: {details.name}\nمسیر نمایه: {details.path}\n"
                         "اگر این همان نمایه اختصاصی شماست، «ثبت نمایه انتخاب‌شده» را بزنید."
                )
            else:
                self.profile_status.configure(
                    text="Firefox شناسایی شد، اما هنوز نمایه اختصاصی Vitrin-AI انتخاب نشده است. "
                         "از مدیر نمایه‌های Firefox آن را بسازید یا یک نمایه موجود را انتخاب کنید."
                )
        else:
            self.profile_status.configure(
                text="هیچ نمایه‌ای از نصب فعلی Firefox پیدا نشد. مدیر نمایه‌ها را باز کنید و پس از ساخت/انتخاب، فهرست را تازه‌سازی کنید."
            )

    def _open_firefox_profile_manager(self):
        if self.browser.open_profile_manager():
            messagebox.showinfo(
                "مدیر نمایه‌های Firefox",
                "مدیر نمایه‌های همان Firefox نصب‌شده باز شد.\n\n"
                "برای ساخت نمایه اختصاصی: Create Profile را انتخاب کنید، نام Vitrin-AI را وارد کنید و مراحل را تا پایان ادامه دهید.\n"
                "Firefox را ببندید یا پنجره مدیر نمایه را تمام کنید؛ سپس به ویترین برگردید و «به‌روزرسانی فهرست» را بزنید.\n"
                "نمایه شخصی فعلی خود را حذف یا تغییر ندهید.",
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
        ttk.Button(actions, text="بازبینی QA محتوا", command=self.record_content_qa_dialog).pack(side="right", padx=4)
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
        criteria = [
            ("sources_and_claims_verified", "منابع و ادعاهای factual بررسی و راستی‌آزمایی شده‌اند؟"),
            ("facts_and_numbers_checked", "اعداد، تاریخ‌ها و اطلاعات با منبع اولیه تطبیق داده شده‌اند؟"),
            ("media_and_font_rights_cleared", "حق استفاده از تصویر، ویدئو، موسیقی و فونت روشن است؟"),
            ("privacy_and_consent_checked", "حریم خصوصی و رضایت اشخاص/مشتری رعایت شده است؟"),
            ("brand_voice_checked", "محتوا با هویت و لحن برند سازگار است؟"),
            ("proofread_and_formatted", "املاء، نگارش و قالب‌بندی بازبینی شده است؟"),
            ("platform_policy_checked", "قواعد پلتفرم و محدودیت‌های ضداسپم بررسی شده‌اند؟"),
        ]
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
        if item["status"] == "approved" and str(item["destination"]).startswith("eitaayar:"):
            attempted = self.store.db.execute(
                """SELECT 1 FROM events WHERE entity_id=?
                   AND event_type IN ('eitaayar.send_started','eitaayar.message_sent')
                   LIMIT 1""",
                (approval_id,),
            ).fetchone()
            if attempted:
                messagebox.showwarning(
                    "ارسال قبلاً آغاز شده است",
                    "برای جلوگیری از انتشار تکراری، درخواست تأییدشده دوباره ارسال نمی‌شود. "
                    "ابتدا کانال ایتا را دستی بررسی کن.",
                    parent=self.root,
                )
            else:
                self._show_approved_send_recovery_popup(item)
            return
        if item["status"] != "pending":
            messagebox.showinfo("درخواست فعال نیست", "فقط درخواست‌های در انتظار قابل تصمیم‌گیری‌اند.", parent=self.root)
            return
        self._show_approval_popup(item)

    def _show_approved_send_recovery_popup(self, item):
        if self._active_approval_popup is not None and self._active_approval_popup.winfo_exists():
            return
        window = tk.Toplevel(self.root)
        self._active_approval_popup = window
        window.title("بازیابی تأیید ثبت‌شده؛ ارسال هنوز شروع نشده")
        window.geometry("760x620")
        window.minsize(600, 460)
        window.configure(bg=BG)
        window.transient(self.root)
        body = ttk.Frame(window, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="تأیید قبلی ثبت شده، اما ارسال آغاز نشده است.",
                  style="Title.TLabel").pack(anchor="e", pady=(0, 10))
        ttk.Label(body, text=f"مقصد دقیق: {item['destination']}",
                  wraplength=700).pack(anchor="e", fill="x", pady=4)
        ttk.Label(body, text="متن کامل مصوب:", style="Muted.TLabel").pack(anchor="e", pady=(10, 4))
        message_box = tk.Text(
            body, height=13, wrap="word", font=("Segoe UI", 10),
            bg=PANEL, fg=TEXT, relief="flat", padx=10, pady=10,
        )
        message_box.pack(fill="both", expand=True)
        message_box.insert("1.0", item["message"])
        message_box.configure(state="disabled")
        ttk.Label(
            body,
            text="هیچ درخواست شبکه‌ای با رویداد شروع ارسال ثبت نشده است. اگر کانال را بررسی کرده‌ای "
                 "و پیام در آن وجود ندارد، می‌توانی ارسال را اکنون آغاز کنی. پس از ثبت رویداد شروع، "
                 "ارسال دوباره خودکار مسدود خواهد شد.",
            style="Muted.TLabel", justify="right", wraplength=700,
        ).pack(anchor="e", fill="x", pady=8)

        def resume():
            window.destroy()
            self._active_approval_popup = None
            self._publish_approved_eitaayar(item["id"])

        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=(8, 0))
        attachments = item.get("attachments", [])
        if attachments:
            attachment = attachments[0]
            ttk.Button(
                controls, text="بازکردن رسانه",
                command=lambda: self._open_local_file(
                    attachment["path"], expected_sha256=attachment["sha256"],
                    expected_size=attachment["size"], parent=window,
                ),
            ).pack(side="right", padx=4)
        ttk.Button(
            controls, text="تأیید شروع ارسال اکنون", command=resume,
            style="Accent.TButton",
        ).pack(side="right", padx=4)
        ttk.Button(controls, text="بازگشت", command=window.destroy).pack(side="right", padx=4)
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.lift()
        window.focus_force()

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
        ttk.Label(body, text="درخواست تأیید پیام بیرونی", style="Title.TLabel").pack(anchor="e", pady=(0, 12))
        eitaa_publication = str(item["destination"]).startswith("eitaayar:")
        linked_snapshot = None
        snapshot_error = ""
        if eitaa_publication:
            try:
                linked_snapshot = self._approved_content_snapshot_for_publication(item["id"])
            except EitaaYarError as exc:
                snapshot_error = str(exc)
        ttk.Label(body, text=f"مقصد دقیق: {item['destination']}", wraplength=700).pack(anchor="e", fill="x", pady=5)
        if linked_snapshot:
            linked_draft = linked_snapshot["draft"]
            ttk.Label(
                body, text=f"عنوان پست: {linked_draft['title']}",
                style="Section.TLabel", wraplength=700, justify="right",
            ).pack(anchor="e", fill="x", pady=4)
            linked_sources = [
                source for source in linked_draft.get("sources", [])
                if isinstance(source, str) and source.startswith("https://")
            ]
            source_text = "\n".join(linked_sources[:5]) if linked_sources else "منبع اینترنتی ثبت‌شده ندارد"
            ttk.Label(
                body, text=f"منابع ثبت‌شده:\n{source_text}",
                style="Muted.TLabel", wraplength=700, justify="right",
            ).pack(anchor="e", fill="x", pady=4)
            ttk.Label(
                body, text=f"QA: موفق | SHA-256 نسخه: {linked_snapshot['sha256'][:16]}…",
                style="Muted.TLabel",
            ).pack(anchor="e", pady=3)
        elif snapshot_error:
            ttk.Label(
                body, text=f"تأیید قبلی دیگر معتبر نیست: {snapshot_error}",
                style="Muted.TLabel", wraplength=700, justify="right",
            ).pack(anchor="e", fill="x", pady=5)
        ttk.Label(body, text=f"شناسه درخواست: {item['id']}", style="Muted.TLabel").pack(anchor="e", pady=3)
        ttk.Label(body, text="متن کامل پیام:", style="Muted.TLabel").pack(anchor="e", pady=(12, 4))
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
        approval_note = (
            "با تأیید، همین متنِ نمایش‌داده‌شده به نام کاربری عمومی کانال ثبت‌شده در ایتایار ارسال می‌شود. "
            "در مستند رسمی بررسی‌شده، متد getChat برای پیش‌بررسی مقصد ذکر نشده است؛ نام کاربری عمومی را با پنل ایتایار تطبیق بده. "
            + ("پیوست نیز دقیقاً با هش نمایش‌داده‌شده ارسال می‌شود؛ هر پست فقط یک رسانه و زیرنویس حداکثر ۱۰۰۰ نویسه دارد."
               if item.get("attachments") else "")
            if str(item["destination"]).startswith("eitaayar:")
            else "تأیید فقط برای همین مقصد، متن و هش پیوست‌ها ثبت می‌شود."
        )
        ttk.Label(body, text=approval_note,
                  style="Muted.TLabel", wraplength=700).pack(anchor="e", fill="x", pady=5)
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=(12, 0))
        approve_button = ttk.Button(
            controls, text="تأیید همین محتوا", style="Accent.TButton",
            command=lambda: self._popup_decide(item["id"], "approved", window),
        )
        approve_button.pack(side="right", padx=4)
        if eitaa_publication and snapshot_error:
            approve_button.configure(state="disabled")
        ttk.Button(controls, text="رد درخواست",
                   command=lambda: self._popup_decide(item["id"], "rejected", window)).pack(side="right", padx=4)
        ttk.Button(controls, text="ویرایش",
                   command=lambda: self._popup_edit(item["id"], window)).pack(side="right", padx=4)
        if attachments:
            attachment = attachments[0]
            ttk.Button(
                controls, text="بازکردن رسانه",
                command=lambda: self._open_local_file(
                    attachment["path"], expected_sha256=attachment["sha256"],
                    expected_size=attachment["size"], parent=window,
                ),
            ).pack(side="right", padx=4)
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
        # The explicit approve/reject button in the full-content review window
        # is the owner's confirmation; do not ask for a redundant second click.
        self.store.decide_approval(approval_id, decision)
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

    def _approved_content_snapshot_for_publication(self, approval_id: str):
        """Resolve the exact QA-reviewed library draft linked when approval was requested."""
        row = self.store.db.execute(
            "SELECT detail FROM events WHERE entity_id=? "
            "AND event_type='eitaayar.content_approval_linked' ORDER BY id DESC LIMIT 1",
            (approval_id,),
        ).fetchone()
        if row is None:
            raise EitaaYarError(
                "این تأیید به نسخه مشخصی از کتابخانه محتوا متصل نیست؛ برای جلوگیری از انتشار نسخه اشتباه، ارسال مسدود شد."
            )
        try:
            content_id, approved_snapshot_sha256 = str(row["detail"]).rsplit(":", 1)
        except (KeyError, ValueError):
            raise EitaaYarError("پیوند نسخه تأییدشده محتوا معتبر نیست؛ ارسال مسدود شد.") from None
        if not content_id or not re.fullmatch(r"[0-9a-f]{64}", approved_snapshot_sha256):
            raise EitaaYarError("شناسه یا هش نسخه تأییدشده محتوا معتبر نیست؛ ارسال مسدود شد.")
        try:
            snapshot = self.operations.content_publication_snapshot(content_id)
        except Exception as exc:
            raise EitaaYarError(
                "خواندن نسخه تأییدشده محتوا ناموفق بود؛ انتشار متوقف شد."
            ) from exc
        if snapshot["sha256"] != approved_snapshot_sha256:
            raise EitaaYarError(
                "عنوان، متن، منابع، QA یا رسانه‌های نسخه پس از درخواست تأیید تغییر کرده‌اند؛ تأیید قبلی دیگر معتبر نیست."
            )
        if snapshot["draft"]["qa_status"] != "passed":
            raise EitaaYarError("وضعیت QA نسخه تأییدشده دیگر موفق نیست؛ انتشار مسدود شد.")
        return snapshot

    def _publish_approved_eitaayar(self, approval_id: str):
        item = next(
            (record for record in self.store.list_approvals() if record["id"] == approval_id),
            None,
        )
        if not item or item["status"] != "approved" or not item["destination"].startswith("eitaayar:"):
            messagebox.showerror("انتشار متوقف شد", "درخواست تأیید معتبر و فعال پیدا نشد.", parent=self.root)
            return
        channel = item["destination"].split(":", 1)[1]
        prior_attempt = self.store.db.execute(
            "SELECT 1 FROM events WHERE entity_id=? AND event_type IN "
            "('eitaayar.send_started','eitaayar.message_sent') LIMIT 1",
            (approval_id,),
        ).fetchone()
        if prior_attempt:
            messagebox.showwarning(
                "جلوگیری از ارسال تکراری",
                "برای این تأیید قبلاً درخواست ارسال آغاز شده است. حتی اگر نتیجه مبهم بوده باشد، "
                "ارسال مجدد خودکار مجاز نیست؛ ابتدا کانال را دستی بررسی کن.",
                parent=self.root,
            )
            return
        configured_channel = self.store.get_setting("eitaayar_channel_id", "").strip()
        try:
            configured_channel = validate_eitaayar_channel_target(
                configured_channel, self.operations.get_channel_profile().get("public_channel_username", "")
            )
            if channel != configured_channel:
                raise EitaaYarError("نام کاربری عمومی مقصد با کانال تنظیم‌شده در اتصال ایتایار یکسان نیست.")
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
            linked_snapshot = self._approved_content_snapshot_for_publication(approval_id)
            linked_draft = linked_snapshot["draft"]
            linked_assets = linked_snapshot["assets"]
            if len(linked_draft["title"]) > 255:
                raise EitaaYarError("عنوان پست برای API ایتایار نباید بیش از ۲۵۵ نویسه باشد.")
            if linked_draft["body"] != item["message"]:
                raise EitaaYarError("متن تأییدشده با نسخه پیوندخورده در کتابخانه یکسان نیست؛ ارسال مسدود شد.")
            if sorted(asset["sha256"] for asset in linked_assets) != sorted(
                asset["sha256"] for asset in approved_assets
            ):
                raise EitaaYarError("رسانه‌های تأییدشده با نسخه پیوندخورده در کتابخانه یکسان نیستند؛ ارسال مسدود شد.")
            if not all(self.operations.verify_content_asset(asset) for asset in linked_assets):
                raise EitaaYarError("تمامیت رسانه نسخه پیوندخورده تغییر کرده است؛ ارسال مسدود شد.")
            token = self.eitaayar_token_store.load()
            self.store._event("eitaayar.send_started", approval_id, item["payload_sha256"])
            self.store.db.commit()
            self.mission_status.configure(
                text="تأیید ثبت شد؛ درخواست انتشار در حال ارسال به API ایتایار است. تا روشن‌شدن نتیجه، ارسال دوباره مسدود است."
            )

            def worker():
                result = None
                error = None
                try:
                    client = EitaaYarClient(token)
                    result = (
                        client.send_file(
                            channel, Path(attachment_paths[0]), caption=item["message"],
                            title=linked_draft["title"],
                            expected_sha256=approved_assets[0]["sha256"],
                            filename=approved_assets[0]["name"],
                        )
                        if attachment_paths
                        else client.send_message(
                            channel, item["message"], title=linked_draft["title"]
                        )
                    )
                    verify_eitaayar_destination(channel, result)
                except (EitaaYarError, OSError, ValueError) as exc:
                    error = str(exc)
                except Exception:
                    error = "خطای غیرمنتظره هنگام ارتباط با ایتایار؛ نتیجه انتشار قطعی نیست."

                def finish():
                    if error:
                        self.store._event(
                            "eitaayar.message_send_failed_or_ambiguous", approval_id, error
                        )
                        self.store.db.commit()
                        self.mission_status.configure(
                            text="نتیجه انتشار قطعی نیست؛ برای جلوگیری از ارسال تکراری، درخواست دوباره فرستاده نمی‌شود."
                        )
                        messagebox.showerror(
                            "نتیجه انتشار قطعی نیست",
                            f"{error}\\n\\nبرای جلوگیری از ارسال تکراری، درخواست دوباره فرستاده نشد. "
                            "ابتدا کانال را دستی بررسی کن.",
                            parent=self.root,
                        )
                    else:
                        self.store._event(
                            "eitaayar.message_sent", approval_id,
                            f"message_id={result.message_id}; chat_id={result.chat_id}; username={result.chat_username}",
                        )
                        self.store.db.commit()
                        self.mission_status.configure(
                            text="API ایتایار درخواست انتشار را پذیرفت؛ نمایش عمومی کانال را بررسی کن."
                        )
                        messagebox.showinfo(
                            "پاسخ API ایتایار موفق بود",
                            f"درخواست ارسال با موفقیت پذیرفته شد.\\nشناسه پیام: {result.message_id}\\n"
                            f"نوع مقصد بازگشتی: {result.chat_type or 'در پاسخ نبود'}\\n"
                            f"نام کاربری مقصد: {result.chat_username or 'در پاسخ نبود'}\\n\\n"
                            "برای تأیید نمایش عمومی، کانال را بازبینی کن. در صورت ابهام، ویترین پیام را خودکار تکرار نمی‌کند.",
                            parent=self.root,
                        )
                    self.refresh()

                try:
                    self.root.after(0, finish)
                except tk.TclError:
                    # The send-started event remains committed, so a later app
                    # session still blocks retries until the owner checks Eitaa.
                    pass

            threading.Thread(target=worker, daemon=True).start()
        except (EitaaYarError, OSError, ValueError) as exc:
            self.store._event("eitaayar.message_send_failed_or_ambiguous", approval_id, str(exc))
            self.store.db.commit()
            messagebox.showerror(
                "آماده‌سازی انتشار ناموفق بود",
                f"{exc}\\n\\nدرخواست ارسال شروع نشد؛ پس از رفع مشکل می‌توان دوباره تأیید کرد.",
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
        try:
            configured_channel = validate_eitaayar_channel_target(
                self.store.get_setting("eitaayar_channel_id", "").strip(),
                self.operations.get_channel_profile().get("public_channel_username", ""),
            )
            if configured_channel != item["destination"]:
                raise EitaaYarError("نام کاربری عمومی کانال با مقصدی که هنگام زمان‌بندی تأیید شده بود یکسان نیست.")
            if item["qa_status"] != "passed":
                raise EitaaYarError("وضعیت QA دیگر موفق نیست.")
            body_digest = hashlib.sha256(item["body"].encode("utf-8")).hexdigest()
            if body_digest != item["approved_body_sha256"]:
                raise EitaaYarError("متن پس از تأیید زمان‌بندی تغییر کرده است.")
            current_assets = self.operations.list_content_assets(item["content_id"])
            approved_assets = item["attachments"]
            if sorted((asset["id"], asset["sha256"]) for asset in current_assets) != sorted(
                (asset["id"], asset["sha256"]) for asset in approved_assets
            ):
                raise EitaaYarError("فهرست رسانه‌ها پس از تأیید زمان‌بندی تغییر کرده است.")
            if not all(self.operations.verify_content_asset(asset) for asset in current_assets):
                raise EitaaYarError("هش یکی از فایل‌های رسانه‌ای تغییر کرده است.")
            if len(approved_assets) > 1:
                raise EitaaYarError("زمان‌بندی فقط یک رسانه برای هر پست پشتیبانی می‌کند.")
            if approved_assets and len(item["body"]) > 1000:
                raise EitaaYarError("زیرنویس رسانه بیش از ۱۰۰۰ نویسه است.")
            if not approved_assets and len(item["body"]) > 4000:
                raise EitaaYarError("متن انتشار باید حداکثر ۴۰۰۰ نویسه باشد.")
            token = self.eitaayar_token_store.load()
        except (EitaaYarError, OSError, ValueError) as exc:
            self.operations.reject_ready_scheduled_publication(schedule_id, str(exc))
            self.mission_status.configure(text=f"زمان‌بندی {item['title']} پیش از ارسال متوقف شد: {exc}")
            return

        try:
            if not self.operations.begin_scheduled_publication(schedule_id):
                return
        except OperationsError as exc:
            self.operations.reject_ready_scheduled_publication(schedule_id, str(exc))
            self.mission_status.configure(text=f"زمان‌بندی {item['title']} پیش از ارسال متوقف شد: {exc}")
            return
        self._scheduled_publications_running.add(schedule_id)
        self.mission_status.configure(text=f"در حال انتشار زمان‌بندی‌شده: {item['title']}…")

        def worker():
            result = None
            error = None
            try:
                client = EitaaYarClient(token)
                if approved_assets:
                    result = client.send_file(
                        configured_channel, Path(approved_assets[0]["stored_path"]),
                        caption=item["body"], title=item["title"],
                        expected_sha256=approved_assets[0]["sha256"],
                        filename=approved_assets[0]["name"],
                    )
                else:
                    result = client.send_message(configured_channel, item["body"], title=item["title"])
                # A successful API response is not sufficient: confirm that the
                # returned chat is the exact destination approved in the calendar.
                # A mismatch is treated as ambiguous and is never retried.
                verify_eitaayar_destination(configured_channel, result)
            except Exception as exc:
                error = str(exc)

            def finish():
                self._scheduled_publications_running.discard(schedule_id)
                if error:
                    self.operations.fail_scheduled_publication(schedule_id, error, ambiguous=True)
                    self.mission_status.configure(
                        text=f"نتیجه انتشار «{item['title']}» نامشخص است؛ برای جلوگیری از تکرار، ارسال مجدد انجام نمی‌شود."
                    )
                    return
                try:
                    verify_eitaayar_destination(configured_channel, result)
                except EitaaYarError as exc:
                    self.operations.fail_scheduled_publication(schedule_id, str(exc), ambiguous=True)
                    self.mission_status.configure(
                        text="API پاسخ داد اما هویت مقصد تطبیق نداشت؛ نتیجه نامشخص است و باید کانال دستی بررسی شود."
                    )
                    return
                self.operations.complete_scheduled_publication(
                    schedule_id, message_id=result.message_id, chat_id=result.chat_id,
                    chat_username=result.chat_username,
                )
                self.mission_status.configure(
                    text=f"انتشار زمان‌بندی‌شده «{item['title']}» توسط API پذیرفته شد؛ نمایش عمومی را در کانال بررسی کن."
                )

            try:
                self.root.after(0, finish)
            except tk.TclError:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _popup_edit(self, approval_id, window):
        window.destroy()
        self.edit_approval_by_id(approval_id)

    def _ai_tab(self):
        ttk.Button(self.ai_tab, text="بازگشت به صفحه اصلی", command=self.show_home).pack(anchor="w", pady=(0, 8))
        ttk.Label(self.ai_tab, text="مسیرهای هوش مصنوعی و وضعیت اتصال",
                  style="Title.TLabel").pack(anchor="e", pady=(4, 12))
        warning = (
            "مسیر اصلی هوش مصنوعی: ChatGPT Web با حساب رایگان شما در Firefox و نمایه ثابت Vitrin-AI. "
            "گفت‌وگوی متنی رایگان است؛ دسترسی مدل‌ها و ابزارها، سرعت و محدودیت‌ها ممکن است با ظرفیت و سیاست حساب تغییر کند. "
            "اگر محدودیت رایگان تمام شد، صبر کن تا بازنشانی شود؛ هیچ ارتقا، پرداخت یا گزینه پولی را فعال نکن.\n"
            "ویترین ارسال یا استخراج خودکار پاسخ ChatGPT را انجام نمی‌دهد؛ این مسیر دستی است. "
            "مسیر API رایگان Groq جداگانه و تا تکمیل تأییدهای حریم خصوصی، ZDR، طرح رایگان و کلید محلی قفل می‌ماند. "
            "آزمون دسترسی سایت فقط پاسخ صفحه را بررسی می‌کند و ورود حساب یا امکان ارسال پیام را تضمین نمی‌کند.\n"
            "متن و فایل ارسالی به سرویس OpenAI می‌رود. اطلاعات محرمانه، پیام خصوصی مشتری، رمز یا داده مالی را بدون مجوز و بررسی تنظیمات حریم خصوصی وارد نکن."
        )
        ttk.Label(self.ai_tab, text=warning, justify="right", style="Muted.TLabel",
                  wraplength=980).pack(anchor="e", fill="x", pady=(0, 14))
        selector = ttk.Frame(self.ai_tab)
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
        ttk.Button(selector, text="باز کردن سایت", command=self.open_selected_ai_provider,
                   style="Accent.TButton").pack(side="right", padx=5)
        ttk.Button(selector, text="آزمون دسترسی همین اینترنت", command=self.probe_selected_ai_provider).pack(side="right", padx=5)
        self.ai_provider_info = ttk.Label(
            self.ai_tab, text="", style="Muted.TLabel", justify="right", wraplength=980
        )
        self.ai_provider_info.pack(anchor="e", fill="x", pady=8)
        self.ai_status = ttk.Label(
            self.ai_tab,
            text="برای بررسی واقعی دسترسی، VPN را خاموش کن و «آزمون دسترسی همین اینترنت» را بزن.",
            style="Muted.TLabel", wraplength=980,
        )
        self.ai_status.pack(anchor="e", fill="x", pady=8)
        controls = ttk.Frame(self.ai_tab)
        controls.pack(anchor="e", pady=8)
        ttk.Button(controls, text="ثبت پاسخ مأموریت انتخاب‌شده",
                   command=self.import_web_ai_response).pack(side="right", padx=4)
        self._show_ai_provider_info()
        self._build_groq_controls()
        self._build_eitaayar_controls()

    def _build_groq_controls(self):
        panel = ttk.LabelFrame(self.ai_tab, text="اتصال API با کنترل حریم خصوصی", padding=12)
        panel.pack(fill="x", pady=12)
        ttk.Label(panel, text=(
            "Groq استنتاج را پیش‌فرض نگه نمی‌دارد، اما ممکن است برای پایش خطا/سوءاستفاده تا ۳۰ روز ثبت کند. "
            "ZDR این ثبت را غیرفعال می‌کند. پردازش ابری در آمریکا انجام می‌شود. "
            "داده خصوصی مشتری و اطلاعات محرمانه در این نسخه همیشه مسدود است. "
            "تأیید Free در این برنامه خوداظهاری است؛ API پلن حساب یا وجود روش پرداخت را قابل‌راستی‌آزمایی نمی‌کند. "
            "اگر حساب Developer یا روش پرداخت فعال باشد، مصرف API ممکن است هزینه داشته باشد؛ برای حفظ شرط بدون هزینه، آن را فعال نکن."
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
            "free_tier_confirmed": "حساب واقعاً روی Free است؛ روش پرداخت یا Developer plan فعال نیست.",
            "zdr_confirmed": "فعال‌بودن ZDR را شخصاً در حساب Groq بررسی و تأیید کرده‌ام.",
            "us_processing_accepted": "پردازش ابری در آمریکا را می‌پذیرم.",
        }
        for key, label in labels.items():
            ttk.Checkbutton(panel, text=label, variable=self.groq_consent_vars[key]).pack(anchor="e", pady=2)
        ttk.Label(
            panel,
            text="مدل اصلی تولید: OpenAI GPT-OSS 120B؛ گزینه سریع‌تر: GPT-OSS 20B. "
                 "Qwen 3.8 27B فقط در آزمون مقایسه کیفیت فارسی اجرا می‌شود و برای تولید روزمره انتخاب‌پذیر نیست. "
                 "با پایان سهمیه رایگان، ویترین متوقف می‌شود و به مدل پولی یا سرویس دیگر سوئیچ نمی‌کند.",
            style="Muted.TLabel", justify="right", wraplength=950,
        ).pack(anchor="e", fill="x", pady=(0, 6))
        model_row = ttk.Frame(panel)
        model_row.pack(fill="x", pady=6)
        ttk.Label(model_row, text="شناسه مدل Groq:").pack(side="right", padx=5)
        from .ai_provider import SUGGESTED_MODELS
        self.groq_model_var = tk.StringVar(value=self.groq_ai.selected_model())
        ttk.Combobox(
            model_row, textvariable=self.groq_model_var, values=SUGGESTED_MODELS,
            width=42, justify="left",
        ).pack(side="right", padx=5)
        ttk.Label(
            model_row, text="می‌توانی شناسه مدل دیگری را که در حساب Groq فعال است وارد کنی.",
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
        ttk.Button(actions, text="آزمون اتصال کوتاه (۱ درخواست)", command=self.run_groq_connection_test,
                   style="Accent.TButton").pack(side="right", padx=4)
        ttk.Button(actions, text="مقایسه کیفیت مدل‌ها (۶ درخواست)", command=self.run_groq_benchmark).pack(side="right", padx=4)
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

    def run_groq_connection_test(self):
        if not self.groq_ai.is_ready():
            messagebox.showwarning(
                "اتصال قفل است",
                "تأییدهای حریم خصوصی را کامل و کلید API را ذخیره کن.",
                parent=self.root,
            )
            return
        self.groq_status.configure(
            text="آزمون اتصال کوتاه با یک درخواست مصنوعی و بدون داده شخصی در حال اجراست…"
        )

        def worker():
            try:
                result = self.groq_ai.test_connection()
                detail = (
                    f"اتصال موفق است؛ مدل: {result['model']}؛ "
                    f"مصرف این آزمون: {result['usage']['total_tokens']} توکن."
                )
            except Exception as exc:
                detail = f"آزمون اتصال ناموفق بود: {exc}"
            try:
                self.root.after(0, lambda value=detail: self.groq_status.configure(text=value))
            except tk.TclError:
                pass

        threading.Thread(target=worker, daemon=True).start()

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
            try:
                rows = []
                for model in models:
                    for label, prompt in cases:
                        result = self.groq_ai.evaluate(model=model, prompt=prompt)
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
        threading.Thread(target=worker, daemon=True).start()

    def _build_eitaayar_controls(self):
        panel = ttk.LabelFrame(self.ai_tab, text="اتصال مستقیم انتشار کانال از طریق ایتایار", padding=12)
        panel.pack(fill="x", pady=12)
        ttk.Label(
            panel,
            text="توکن را از پنل ایتایار دریافت کن و نام کاربری عمومی کانال را بدون @ وارد کن؛ این نام باید با مشخصات کانال یکسان باشد. "
                 "توکن فقط با DPAPI ویندوز برای همین کاربر رمزگذاری می‌شود. آزمون اتصال فقط getMe را اجرا می‌کند "
                 "و هیچ پیامی نمی‌فرستد. برای جلوگیری از ارسال پیام شخصی، شناسه عددی پذیرفته نمی‌شود و فقط username عمومی کانال مجاز است؛ "
                 "بنابراین مقصدی که وارد می‌کنی باید دقیقاً نام کاربری عمومی همان کانال باشد.",
            style="Muted.TLabel", justify="right", wraplength=950,
        ).pack(anchor="e", fill="x", pady=(0, 8))
        token_row = ttk.Frame(panel)
        token_row.pack(fill="x", pady=4)
        ttk.Label(token_row, text="توکن ایتایار:").pack(side="right", padx=5)
        self.eitaayar_token_var = tk.StringVar()
        ttk.Entry(token_row, textvariable=self.eitaayar_token_var, show="•", width=54).pack(side="right", padx=5)
        channel_row = ttk.Frame(panel)
        channel_row.pack(fill="x", pady=4)
        ttk.Label(channel_row, text="نام کاربری عمومی کانال:").pack(side="right", padx=5)
        self.eitaayar_channel_var = tk.StringVar(value=self.store.get_setting("eitaayar_channel_id", ""))
        ttk.Entry(channel_row, textvariable=self.eitaayar_channel_var, width=40, justify="left").pack(side="right", padx=5)
        actions = ttk.Frame(panel)
        actions.pack(anchor="e", pady=5)
        ttk.Button(actions, text="ذخیره اتصال", command=self.save_eitaayar_settings).pack(side="right", padx=4)
        ttk.Button(actions, text="آزمون امن اتصال (بدون ارسال پیام)",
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
        channel = self.eitaayar_channel_var.get().strip()
        try:
            channel = validate_eitaayar_channel_target(
                channel,
                self.operations.get_channel_profile().get("public_channel_username", ""),
            )
            token = self.eitaayar_token_var.get().strip()
            if token:
                self.eitaayar_token_store.save(token)
                self.eitaayar_token_var.set("")
            elif not self.eitaayar_token_store.path.is_file():
                raise EitaaYarError("ابتدا توکن ایتایار را وارد کن.")
            self.store.set_setting("eitaayar_channel_id", channel)
            detail = "توکن و نام کاربری مقصد با پروفایل کانال تطبیق دارند؛ آزمون getMe را اجرا کن. این آزمون هنوز دسترسی انتشار در کانال را اثبات نمی‌کند."
            self.eitaayar_status.configure(text=detail)
            if hasattr(self, "home_eitaayar_status"):
                self.home_eitaayar_status.configure(text=f"API ایتایار: {detail}")
            return True
        except (EitaaYarError, OSError) as exc:
            messagebox.showerror("تنظیم اتصال ایتایار", str(exc), parent=self.root)
            return False

    def delete_eitaayar_token(self):
        self.eitaayar_token_store.delete()
        detail = "توکن رمزگذاری‌شده از این رایانه حذف شد."
        self.eitaayar_status.configure(text=detail)
        if hasattr(self, "home_eitaayar_status"):
            self.home_eitaayar_status.configure(text=f"API ایتایار: {detail}")

    def test_eitaayar_connection(self):
        try:
            if not self.save_eitaayar_settings():
                return
            if not self.eitaayar_token_store.path.is_file():
                return
            token = self.eitaayar_token_store.load()
        except (EitaaYarError, OSError):
            return
        self.eitaayar_status.configure(text="در حال اجرای getMe؛ هیچ پیامی ارسال نمی‌شود…")
        def worker():
            try:
                bot = EitaaYarClient(token).get_me()
                detail = f"اتصال API موفق است؛ بات: {bot.first_name or bot.username or bot.bot_id}. این آزمون مقصد کانال را تأیید نمی‌کند."
            except Exception as exc:
                detail = f"اتصال API ناموفق بود: {exc}"
            try:
                def update_status():
                    self.eitaayar_status.configure(text=detail)
                    if hasattr(self, "home_eitaayar_status"):
                        self.home_eitaayar_status.configure(text=f"API ایتایار: {detail}")
                self.root.after(0, update_status)
            except tk.TclError:
                pass
        threading.Thread(target=worker, daemon=True).start()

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
        self.ai_status.configure(text="در حال بررسی دسترسی سایت از اینترنت فعلی این رایانه…")
        provider_id = self.ai_provider_id

        def worker():
            ok, detail = probe_ai_provider(provider_id)
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            status = "پاسخ دریافت شد" if ok else "دسترسی تأیید نشد"
            message = (
                f"{status} — {detail} — زمان آزمون: {stamp}. "
                "این آزمون فقط دسترسی صفحه اصلی را می‌سنجد و VPN را تشخیص نمی‌دهد؛ "
                "برای آزمون بدون فیلترشکن، خودت VPN را خاموش نگه دار."
            )

            def finish():
                self.ai_status.configure(text=message)

            try:
                self.root.after(0, finish)
            except tk.TclError:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def refresh_ai_status(self):
        if hasattr(self, "ai_status"):
            self.ai_status.configure(
                text="مسیر فعلی: سرویس وب منتخب در Firefox؛ ارسال پرامپت و بازگرداندن پاسخ دستی است. "
                     "آزمون دسترسی باید از شبکه واقعی داخل ایران و با VPN خاموش انجام شود."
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
        try:
            path = self.store.backup_snapshot(app_data_dir() / "backups")
            self.backup_scheduler.mark_completed(path)
        except Exception as exc:
            messagebox.showwarning("پشتیبان‌گیری خودکار", f"پشتیبان‌گیری هنگام خروج ناموفق بود: {exc}", parent=self.root)
        self.store.close()
        self.root.destroy()


def main():
    smoke_test = "--smoke-test" in sys.argv[1:]
    root = tk.Tk()
    if smoke_test:
        root.withdraw()
        root._vitrin_smoke_test = True
    try:
        app = VitrinApp(root)
    except (DatabaseIntegrityError, ValueError) as exc:
        messagebox.showerror("راه‌اندازی ویترین", str(exc), parent=root)
        root.destroy()
        if smoke_test:
            raise RuntimeError("Windows package startup smoke test could not construct the desktop application.") from exc
        return
    if smoke_test:
        try:
            root.update_idletasks()
            required_widgets = (
                app.home_canvas, app.home_scrollbar, app.start_button,
                app.scope_combo, app.home_channel_connection_status,
            )
            if not all(widget.winfo_exists() for widget in required_widgets):
                raise RuntimeError("Windows package startup smoke test: required channel UI widgets are missing.")
        finally:
            app.store.close()
            try:
                root.destroy()
            except tk.TclError:
                pass
        return
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()


if __name__ == "__main__":
    main()
