from __future__ import annotations

import sys
import hashlib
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
from .web_handoff import WebAIHandoff, WebAIHandoffError
from .ai_provider import AIConsent, AIProviderError, GroqAIProvider, WindowsDPAPISecretStore, PRIMARY_MODEL, EVALUATION_ONLY_MODELS
from .missions import MissionManager, MissionError, MISSION_SCOPES
from .mission_executor import GroqMissionExecutor, MissionExecutionError
from .research import ResearchError, collect_market_research, collect_market_pages, persist_research_results
from .eitaa import (EitaaInbox, MarionetteClient, inspect_eitaa_page, EitaaConnectionError, EitaaPageError, ingest_visible_messages_with_owner_acceptance)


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
        self.root.title(f"ویترین | دستیار هوشمند کسب‌وکار — {__version__}")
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
        self.missions = MissionManager(self.store)
        self.eitaa_inbox = EitaaInbox(self.store)
        self.w02_evidence_path = resource_path("docs/reference/W02_Market_Evidence.csv")
        self.w02_import_error = ""
        try:
            self.w02_imported_count = self.operations.import_market_evidence_csv(
                self.w02_evidence_path, version="0.3"
            )
        except OperationsError as exc:
            self.w02_imported_count = 0
            self.w02_import_error = str(exc)
        self.browser = FirefoxProfile(self.store.get_setting("firefox_profile_name", PROFILE_NAME))
        self._notified_pending = set()
        self._active_approval_popup = None
        self.web_handoff = WebAIHandoff(self.store, app_data_dir() / "deliveries")
        self.groq_ai = GroqAIProvider(self.store, WindowsDPAPISecretStore(app_data_dir() / "secrets" / "groq.key.dpapi"))
        self.mission_executor = GroqMissionExecutor(self.missions, self.groq_ai, app_data_dir() / "deliveries")
        self._api_mission_running = set()
        self._research_running = set()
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
        if self.w02_import_error:
            messagebox.showwarning("ورود شواهد W02", self.w02_import_error, parent=self.root)
        self.root.after(1000, self._poll_pending_approvals)
        self.root.after(5000, self._scheduled_backup_tick)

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
        ttk.Label(header, text="دستیار هوشمند کسب‌وکار", style="Muted.TLabel").pack(side="right", padx=14)
        self.health = ttk.Label(header, text="محیط محلی ویترین | نسخه آزمایشی", style="Muted.TLabel")
        self.health.pack(side="left")

        # Only the three owner-facing activities are shown in the main window.
        # Technical workspaces stay internal and are not exposed as navigation.
        self.home = ttk.Frame(self.root, padding=(28, 8, 28, 18))
        self.home.pack(fill="both", expand=True)
        self.tasks = ttk.Frame(self.root, padding=18)
        self.approvals = ttk.Frame(self.root, padding=18)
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
            text="تو فقط پروژه را تعریف می‌کنی یا موارد نیازمند تصمیم را تأیید و اصلاح می‌کنی؛ کارهای داخلی باید بر عهده ویترین باشد.",
            style="PanelMuted.TLabel", justify="right", wraplength=1080,
        ).pack(anchor="e", pady=(4, 0))

        start_panel = ttk.Frame(self.home, style="Panel.TFrame", padding=16)
        start_panel.pack(fill="x", pady=(0, 14))
        ttk.Label(
            start_panel, text="شروع خودکار کار ویترین",
            style="PanelSection.TLabel",
        ).pack(anchor="e")
        ttk.Label(
            start_panel,
            text="به‌صورت پیش‌فرض کل کسب‌وکار بررسی می‌شود. اگر لازم است، یک حوزه محدود انتخاب کن. ویترین برنامه و مراحل داخلی را خودش می‌سازد؛ اقدام بیرونی همچنان نیازمند تأیید دقیق توست.",
            style="PanelMuted.TLabel", justify="right", wraplength=1080,
        ).pack(anchor="e", fill="x", pady=(5, 10))
        scope_row = ttk.Frame(start_panel, style="Panel.TFrame")
        scope_row.pack(fill="x")
        scope_options = [
            (key, label) for key, label in MISSION_SCOPES.items()
            if key != "custom_project"
        ]
        self._scope_by_label = {label: key for key, label in scope_options}
        self.scope_choice = tk.StringVar(value=MISSION_SCOPES["business"])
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
        ttk.Label(
            scope_row,
            text="حوزه‌های پیام ایتا تا زمان تأیید اتصال، فقط برنامه و پیش‌نویس تولید می‌کنند؛ خواندن واقعی پیام هنوز فعال نیست.",
            style="PanelMuted.TLabel", justify="right", wraplength=650,
        ).pack(side="left", padx=10)

        actions = ttk.Frame(self.home)
        actions.pack(fill="x", pady=(0, 14))
        for col in range(3):
            actions.columnconfigure(col, weight=1, uniform="owner-actions")

        project = ttk.Frame(actions, style="Panel.TFrame", padding=16)
        project.grid(row=0, column=2, sticky="nsew", padx=(0, 6))
        ttk.Label(project, text="۱. اجرای پروژه", style="PanelSection.TLabel").pack(anchor="e")
        ttk.Label(
            project, text="نتیجه موردنظرت را توضیح بده؛ برنامه‌ریزی و تقسیم کار باید بر عهده ویترین باشد.",
            style="PanelMuted.TLabel", justify="right", wraplength=300,
        ).pack(anchor="e", fill="x", pady=(8, 12))
        ttk.Button(project, text="سپردن پروژه جدید", style="Accent.TButton",
                   command=self.open_project_intake).pack(anchor="e")

        channel = ttk.Frame(actions, style="Panel.TFrame", padding=16)
        channel.grid(row=0, column=1, sticky="nsew", padx=6)
        ttk.Label(channel, text="۲. پیام در کانال", style="PanelSection.TLabel").pack(anchor="e")
        ttk.Label(
            channel, text="تهیه و انتشار پیام کانال؛ پیش از انتشار باید متن و مقصد را تأیید کنی.",
            style="PanelMuted.TLabel", justify="right", wraplength=300,
        ).pack(anchor="e", fill="x", pady=(8, 8))
        ttk.Label(
            channel, text="هنوز فعال نیست: اتصال و خواندن/ارسال ایتا پیاده‌سازی و آزموده نشده است.",
            style="PanelMuted.TLabel", justify="right", wraplength=300,
        ).pack(anchor="e", fill="x", pady=(0, 8))
        ttk.Button(channel, text="در انتظار فعال‌سازی", state="disabled").pack(anchor="e")

        private = ttk.Frame(actions, style="Panel.TFrame", padding=16)
        private.grid(row=0, column=0, sticky="nsew", padx=(6, 0))
        ttk.Label(private, text="۳. پیام شخصی", style="PanelSection.TLabel").pack(anchor="e")
        ttk.Label(
            private, text="بررسی پیام‌های دریافتی و آماده‌سازی پاسخ؛ ارسال فقط پس از تأیید تو.",
            style="PanelMuted.TLabel", justify="right", wraplength=300,
        ).pack(anchor="e", fill="x", pady=(8, 8))
        ttk.Label(
            private, text="هنوز فعال نیست: اتصال و خواندن/ارسال ایتا پیاده‌سازی و آزموده نشده است.",
            style="PanelMuted.TLabel", justify="right", wraplength=300,
        ).pack(anchor="e", fill="x", pady=(0, 8))
        ttk.Button(private, text="در انتظار فعال‌سازی", state="disabled").pack(anchor="e")

        status = ttk.Frame(self.home, style="Panel.TFrame", padding=12)
        status.pack(fill="x", pady=(0, 12))
        self.mission_status = ttk.Label(
            status,
            text="وضعیت: آماده دریافت پروژه. اجرای هوش مصنوعی فعلاً از طریق ارسال و دریافت دستی در مرورگر انجام می‌شود.",
            style="PanelMuted.TLabel", justify="right", wraplength=1080,
        )
        self.mission_status.pack(anchor="e", fill="x")

        approvals = ttk.Frame(self.home, style="Panel.TFrame", padding=12)
        approvals.pack(fill="x", pady=(0, 12))
        approval_header = ttk.Frame(approvals, style="Panel.TFrame")
        approval_header.pack(fill="x", pady=(0, 8))
        ttk.Label(approval_header, text="مواردی که تصمیم تو را می‌خواهند",
                   style="PanelSection.TLabel").pack(side="right")
        self.approval_count = ttk.Label(approval_header, text="۰ مورد", style="PanelMuted.TLabel")
        self.approval_count.pack(side="left")
        self.approval_tree = ttk.Treeview(
            approvals, columns=("destination", "message", "status"), show="headings", height=3,
        )
        for key, label, width in (
            ("destination", "مقصد", 220), ("message", "متن پیشنهادی", 660), ("status", "وضعیت", 110),
        ):
            self.approval_tree.heading(key, text=label)
            self.approval_tree.column(key, width=width, anchor="e")
        self.approval_tree.pack(fill="x")
        approval_controls = ttk.Frame(approvals, style="Panel.TFrame")
        approval_controls.pack(fill="x", pady=(8, 0))
        ttk.Button(approval_controls, text="تأیید مورد انتخاب‌شده", style="Accent.TButton",
                   command=lambda: self.decide("approved")).pack(side="right", padx=3)
        ttk.Button(approval_controls, text="اصلاح متن یا مقصد",
                   command=self.edit_approval).pack(side="right", padx=3)
        ttk.Button(approval_controls, text="رد درخواست",
                   command=lambda: self.decide("rejected")).pack(side="right", padx=3)

        deliveries = ttk.Frame(self.home, style="Panel.TFrame", padding=12)
        deliveries.pack(fill="both", expand=True)
        delivery_header = ttk.Frame(deliveries, style="Panel.TFrame")
        delivery_header.pack(fill="x", pady=(0, 8))
        ttk.Label(delivery_header, text="پروژه‌ها و خروجی‌ها", style="PanelSection.TLabel").pack(side="right")
        ttk.Button(delivery_header, text="ثبت پاسخ و بررسی خروجی",
                   command=self.import_web_ai_response).pack(side="left", padx=3)
        ttk.Button(delivery_header, text="درخواست اصلاح خروجی",
                   command=self.request_mission_revision).pack(side="left", padx=3)
        ttk.Button(delivery_header, text="اجرای مأموریت با API رایگان",
                   command=self.execute_selected_mission_with_groq,
                   style="Accent.TButton").pack(side="left", padx=3)
        self.mission_tree = ttk.Treeview(
            deliveries, columns=("status", "created", "title"), show="headings", height=5,
        )
        for key, label, width in (
            ("status", "وضعیت", 180), ("created", "زمان", 170), ("title", "پروژه / خروجی", 680),
        ):
            self.mission_tree.heading(key, text=label)
            self.mission_tree.column(key, width=width, anchor="e")
        self.mission_tree.pack(fill="both", expand=True)
        self.mission_tree.bind("<<TreeviewSelect>>", self.show_mission_detail)
        self.mission_detail = ttk.Label(
            deliveries, text="هنوز پروژه‌ای ثبت نشده است.", style="PanelMuted.TLabel",
            justify="right", wraplength=1080,
        )
        self.mission_detail.pack(anchor="e", fill="x", pady=(8, 0))

        footer = ttk.Frame(self.home)
        footer.pack(fill="x", pady=(8, 0))
        self.backup_status = ttk.Label(footer, text="", style="PanelMuted.TLabel")
        self.backup_status.pack(side="right")
        ttk.Button(footer, text="تنظیم اتصال هوش مصنوعی", command=self.show_ai_settings).pack(side="left")

    def show_ai_settings(self):
        self.home.pack_forget()
        self.ai_tab.pack(fill="both", expand=True)

    def show_home(self):
        self.ai_tab.pack_forget()
        self.home.pack(fill="both", expand=True)

    def start_selected_mission(self):
        if self._start_running:
            return
        scope = self._scope_by_label.get(self.scope_choice.get(), "business")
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
                        self._dispatch_mission(mission_id)
                        self.mission_status.configure(
                            text="مأموریت ناتمام قبلی دوباره انتخاب شد؛ برای جلوگیری از کار تکراری، مأموریت تازه ساخته نشد."
                        )
                else:
                    self.mission_status.configure(
                        text="این حوزه از قبل مأموریتی در انتظار بازگشت پاسخ دارد؛ همان مورد انتخاب شد و مأموریت تازه ساخته نشد."
                    )
                return

            try:
                mission_id = self.missions.create(scope=scope)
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
                launched = self._dispatch_mission(mission_id)
                if launched:
                    self.mission_status.configure(
                        text="مأموریت شروع شد و پرامپت در مرورگر آماده است؛ ارسال و بازگرداندن پاسخ ChatGPT همچنان دستی است."
                    )
                else:
                    self.mission_status.configure(
                        text="مأموریت در صف امن باقی ماند؛ اتصال هوش مصنوعی آماده نشد."
                    )
        finally:
            self._start_running = False
            self.start_button.configure(state="normal")


    def _collect_public_research_before_approval(self, mission_id: str) -> None:
        """Collect visible public search snippets off the UI thread before consent preview."""
        if mission_id in self._research_running:
            return
        self._research_running.add(mission_id)
        self.mission_status.configure(
            text="در حال آماده‌سازی Firefox اختصاصی و گردآوری سرنخ‌های عمومی بازار؛ هنوز هیچ داده‌ای به Groq ارسال نشده است…"
        )

        def worker():
            sources = []
            pages = []
            error = None
            try:
                if not self.browser.open_public_research():
                    raise ResearchError(self.browser.last_error or "Firefox اختصاصی باز نشد.")
                deadline = time.monotonic() + 20
                last_error = None
                while time.monotonic() < deadline:
                    client = MarionetteClient(timeout=12.0)
                    try:
                        with client:
                            sources = collect_market_research(client)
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
                        text="تحقیق عمومی در Firefox کامل نشد؛ منابع قبلی پاک شدند و S02 باید کمبود شواهد را اعلام کند."
                    )
                    messagebox.showwarning(
                        "تحقیق بازار در دسترس نیست",
                        f"{error}\\n\\nمأموریت بدون منبع زنده و با اعلام صریح کمبود شواهد ادامه می‌یابد.",
                        parent=self.root,
                    )
                else:
                    self.mission_status.configure(
                        text=f"{count} سرنخ جست‌وجو و {len(pages)} متن صفحه عمومی از Firefox ثبت شد؛ همه منابع و متن ارسالی به Groq را بازبینی و تأیید کن."
                    )
                self.execute_selected_mission_with_groq(mission_id, _research_ready=True)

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
        if mission["scope"] == "business" and not _research_ready:
            self._collect_public_research_before_approval(mission_id)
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
                        self.mission_status.configure(text=f"اجرای {result['stage_count']} مرحله پایان یافت؛ خروجی نهایی برای بازبینی آماده است. ادعاها و منابع باید راستی‌آزمایی شوند.")
                        messagebox.showinfo(
                            "خروجی آماده بازبینی است",
                            f"فایل خروجی:\n{result['artifact_path']}\n\n"
                            f"مدل: {result['model']}\n"
                            f"SHA-256: {result['artifact_sha256']}\n\n"
                            "این خروجی تأییدشده یا راستی‌آزمایی‌شده نیست. فقط snippetهای نتایج جست‌وجوی عمومی از Firefox جمع‌آوری شده‌اند؛ محتوای کامل صفحات و صحت ادعاها مستقل بررسی نشده است. هیچ پیام خصوصی خوانده یا اقدام بیرونی انجام نشده است.",
                            parent=self.root,
                        )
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
        """Prepare one mission for manual execution in the selected free web AI."""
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
            return False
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
            window.destroy()
            self.refresh_missions()
            self.refresh()
            self.mission_status.configure(text="پاسخ سرویس وب ثبت شد؛ خروجی داخلی آماده بررسی است.")
            messagebox.showinfo(
                "خروجی ثبت شد",
                f"فایل تحویل ذخیره شد:\n{result['artifact_path']}\n\nSHA-256: {result['artifact_sha256']}",
                parent=self.root,
            )
            next_mission = next(
                (item for item in reversed(self.missions.list_runs())
                 if item["status"] == "waiting_for_executor"),
                None,
            )
            if next_mission:
                self._dispatch_mission(next_mission["id"])
        ttk.Button(window, text="ثبت و تحویل خروجی", command=save_response,
                   style="Accent.TButton").pack(anchor="e", padx=18, pady=(6, 18))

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
        self._mission_cache = self.missions.list_runs()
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
            self.mission_status.configure(text="آماده دریافت مأموریت؛ هنوز مأموریتی ثبت نشده است.")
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

    def _approvals_tab(self):
        top = ttk.Frame(self.approvals)
        top.pack(fill="x", pady=(0, 12))
        ttk.Label(top, text="درخواست‌های ارسال پیام", style="Title.TLabel").pack(side="right")
        ttk.Button(top, text="درخواست جدید +", command=self.add_approval,
                   style="Accent.TButton").pack(side="left")
        self.approval_tree = ttk.Treeview(
            self.approvals, columns=("status", "destination", "message"),
            show="headings", height=12
        )
        for key, title, width in [("status", "وضعیت", 110), ("destination", "مقصد", 230),
                                  ("message", "متن پیام", 600)]:
            self.approval_tree.heading(key, text=title)
            self.approval_tree.column(key, width=width, anchor="e")
        self.approval_tree.pack(fill="both", expand=True)
        buttons = ttk.Frame(self.approvals)
        buttons.pack(fill="x", pady=12)
        ttk.Button(buttons, text="تأیید", command=lambda: self.decide("approved")).pack(side="right", padx=4)
        ttk.Button(buttons, text="رد", command=lambda: self.decide("rejected")).pack(side="right", padx=4)
        ttk.Button(buttons, text="ویرایش", command=self.edit_approval).pack(side="right", padx=4)
        ttk.Button(buttons, text="نمایش درخواست", command=self.show_selected_approval).pack(side="right", padx=4)
        ttk.Label(self.approvals,
                  text="تأیید فقط برای همان متن و مقصد ثبت می‌شود؛ در این نسخه هیچ پیامی ارسال نمی‌شود.",
                  style="Muted.TLabel").pack(anchor="e", pady=6)

    def _connections_tab(self):
        ttk.Label(self.connections, text="اتصال‌های مرورگری", style="Title.TLabel").pack(anchor="e", pady=(4, 8))
        ttk.Label(
            self.connections,
            text="ویترین از همان نصب Firefox ویندوز استفاده می‌کند؛ نمایه‌ها فقط نشست و اطلاعات مرورگر را از هم جدا می‌کنند.\n"
                 "برای حفظ حریم خصوصی، پیشنهاد می‌شود یک نمایه مستقل به نام Vitrin-AI در Firefox خودتان داشته باشید.\n"
                 "ویترین هیچ Firefox دیگری نصب نمی‌کند و به کوکی‌ها، رمزها یا توکن‌های مرورگر دسترسی نمی‌گیرد.",
            justify="right", style="Muted.TLabel", wraplength=900
        ).pack(anchor="e", fill="x", pady=(0, 18))

        profile_card = ttk.Frame(self.connections, padding=18, style="TFrame")
        profile_card.pack(fill="x", pady=6)
        ttk.Label(profile_card, text="نمایه مورد استفاده ویترین", style="Section.TLabel").pack(anchor="e")
        self.profile_choice = tk.StringVar(value=self.browser.profile_name)
        profile_row = ttk.Frame(profile_card)
        profile_row.pack(fill="x", pady=(12, 4))
        self.profile_combo = ttk.Combobox(profile_row, textvariable=self.profile_choice,
                                          state="readonly", width=34, justify="right")
        self.profile_combo.pack(side="right", padx=5)
        ttk.Button(profile_row, text="ثبت نمایه انتخاب‌شده", command=self._save_firefox_profile,
                   style="Accent.TButton").pack(side="right", padx=5)
        ttk.Button(profile_row, text="به‌روزرسانی فهرست", command=self._refresh_firefox_profiles).pack(side="right", padx=5)
        manager_row = ttk.Frame(profile_card)
        manager_row.pack(fill="x", pady=(10, 0))
        ttk.Button(manager_row, text="باز کردن مدیر نمایه‌های Firefox",
                   command=self._open_firefox_profile_manager).pack(side="right", padx=5)
        self.profile_status = ttk.Label(profile_card, text="", style="Muted.TLabel",
                                         justify="right", wraplength=900)
        self.profile_status.pack(anchor="e", fill="x", pady=(12, 0))

        ttk.Label(self.connections, text="سرویس‌ها", style="Section.TLabel").pack(anchor="e", pady=(24, 8))
        row = ttk.Frame(self.connections)
        row.pack(anchor="e", pady=8)
        ttk.Button(row, text="باز کردن ایتا وب", command=lambda: self.open_browser(EITAA_WEB),
                   style="Accent.TButton").pack(side="right", padx=5)
        ttk.Button(row, text="باز کردن سرویس هوش مصنوعی منتخب",
                   command=self.open_selected_ai_provider).pack(side="right", padx=5)

        eitaa_card = ttk.Frame(self.connections, padding=18, style="TFrame")
        eitaa_card.pack(fill="x", pady=(16, 6))
        ttk.Label(eitaa_card, text="آزمایش خواندن پیام‌های ایتا", style="Section.TLabel").pack(anchor="e")
        ttk.Label(
            eitaa_card,
            text="این اتصال آزمایشی فقط پیام‌های قابل‌مشاهده در صفحه وب ایتا را می‌خواند و در پایگاه محلی ذخیره می‌کند. "
                 "ابتدا Firefox اختصاصی را در حالت کنترل‌شده باز کن، ورود را خودت انجام بده و سپس خواندن را اجرا کن. "
                 "در این مرحله هیچ پیامی ارسال نمی‌شود و تشخیص موضوع فقط قاعده‌محور است.",
            style="Muted.TLabel", justify="right", wraplength=900,
        ).pack(anchor="e", fill="x", pady=(6, 12))
        eitaa_actions = ttk.Frame(eitaa_card)
        eitaa_actions.pack(fill="x")
        ttk.Button(
            eitaa_actions, text="۱. اجرای Firefox کنترل‌شده",
            command=self.start_eitaa_automation, style="Accent.TButton",
        ).pack(side="right", padx=5)
        ttk.Button(
            eitaa_actions, text="۲. خواندن پیام‌های قابل مشاهده",
            command=self.read_eitaa_messages,
        ).pack(side="right", padx=5)
        self.eitaa_status = ttk.Label(
            eitaa_card,
            text="وضعیت: هنوز اتصال آزمایشی اجرا نشده است. نمایه شخصی Firefox دست‌نخورده می‌ماند.",
            style="Muted.TLabel", justify="right", wraplength=900,
        )
        self.eitaa_status.pack(anchor="e", fill="x", pady=(12, 0))
        self.eitaa_tree = ttk.Treeview(
            eitaa_card, columns=("category", "sender", "message"), show="headings", height=6,
        )
        for key, label, width in (
            ("category", "دسته‌بندی اولیه", 150),
            ("sender", "فرستنده", 150),
            ("message", "متن پیام", 620),
        ):
            self.eitaa_tree.heading(key, text=label)
            self.eitaa_tree.column(key, width=width, anchor="e")
        self.eitaa_tree.pack(fill="both", expand=True, pady=(10, 6))
        ttk.Button(
            eitaa_card, text="علامت‌گذاری به‌عنوان بازبینی‌شده",
            command=self.mark_eitaa_message_reviewed,
        ).pack(anchor="e", pady=(2, 0))
        self.refresh_eitaa_inbox()
        self._refresh_firefox_profiles()

    def start_eitaa_automation(self):
        if self.browser.profile_name != PROFILE_NAME:
            messagebox.showwarning(
                "نمایه اختصاصی لازم است",
                "برای اتصال کنترل‌شده، ابتدا نمایه Vitrin-AI را انتخاب و ثبت کن. نمایه شخصی را انتخاب نکن.",
                parent=self.root,
            )
            return
        if not self.browser.open_eitaa_automation():
            messagebox.showerror("اجرای Firefox کنترل‌شده ناموفق بود", self.browser.last_error, parent=self.root)
            return
        self.eitaa_status.configure(
            text="Firefox اختصاصی با کنترل‌گر محلی باز شد. ورود به ایتا را خودت انجام بده؛ سپس «خواندن پیام‌های قابل مشاهده» را بزن. "
                 "اگر این نمایه قبلاً در پنجره دیگری باز بوده، آن را ببند و دوباره اجرا کن."
        )

    def read_eitaa_messages(self):
        self.eitaa_status.configure(text="در حال اتصال به Firefox محلی و بررسی صفحه وب ایتا…")
        self.root.update_idletasks()
        client = MarionetteClient(timeout=4.0)
        try:
            client.connect()
            client.start_session()
            messages = inspect_eitaa_page(client)
            if not messages:
                self.eitaa_status.configure(
                    text="در صفحه فعلی پیام قابل‌خواندن پیدا نشد؛ این نتیجه به معنی خالی بودن صندوق نیست."
                )
                messagebox.showwarning(
                    "پیامی استخراج نشد",
                    "از صفحه فعلی پیام قابل‌خواندن پیدا نشد. ممکن است ورود کامل نشده باشد، گفت‌وگویی باز نباشد "
                    "یا ساختار DOM ایتا با انتخاب‌گرهای آزمایشی تفاوت داشته باشد. هیچ رکوردی ثبت نشد.",
                    parent=self.root,
                )
                return

            def confirm_preview(preview):
                return messagebox.askyesno(
                    "تأیید صحت نمونه‌های ایتا",
                    "پیش از اولین ثبت، نمونه‌های زیر را با همان صفحه ایتا مقایسه کن. "
                    "شناسه گفتگو، فرستنده، زمان و متن باید با صفحه واقعی مطابقت داشته باشند. "
                    "تا پیش از تأیید تو هیچ پیامی در پایگاه محلی ذخیره نمی‌شود. "
                    "این خواندن فقط پیام‌های قابل‌مشاهده صفحه/گفتگوی فعلی را پوشش می‌دهد، نه کل صندوق.\n\n"
                    + preview
                    + "\n\nآیا نمونه‌ها دقیق‌اند و اجازه ثبت پیام‌های قابل‌مشاهده را می‌دهی؟",
                    parent=self.root,
                )

            counts = ingest_visible_messages_with_owner_acceptance(
                self.eitaa_inbox,
                messages,
                accepted_version=self.store.get_setting("eitaa_dom_acceptance_version"),
                current_version=__version__,
                confirm=confirm_preview,
                persist_acceptance=lambda version: self.store.set_setting(
                    "eitaa_dom_acceptance_version", version
                ),
            )
            if not counts["accepted"]:
                self.eitaa_status.configure(
                    text="نمونه‌های ایتا تأیید نشدند؛ هیچ پیام جدیدی در پایگاه محلی ثبت نشد."
                )
                return

            self.refresh_eitaa_inbox()
            self.eitaa_status.configure(
                text=f"خواندن صفحه فعلی انجام شد: {counts['inserted']} پیام جدید، "
                     f"{counts['duplicates']} تکراری، از {len(messages)} پیام قابل‌مشاهده. "
                     "این داده فقط برای بازبینی محلی است؛ کل صندوق و کانال‌ها پیمایش نشده‌اند."
            )
            messagebox.showinfo(
                "خواندن صفحه انجام شد",
                f"{counts['inserted']} پیام جدید و {counts['duplicates']} مورد تکراری ثبت شد.\n\n"
                "فقط پیام‌های قابل‌مشاهده صفحه فعلی خوانده شدند. پاسخ خودکار و ارسال پیام فعال نیست.",
                parent=self.root,
            )
        except (EitaaConnectionError, EitaaPageError, OSError, ValueError) as exc:
            self.eitaa_status.configure(text=f"اتصال/خواندن انجام نشد: {exc}")
            messagebox.showerror("خواندن ایتا ناموفق بود", str(exc), parent=self.root)
        finally:
            client.end_session()

    def refresh_eitaa_inbox(self):
        if not hasattr(self, "eitaa_tree"):
            return
        for item in self.eitaa_tree.get_children():
            self.eitaa_tree.delete(item)
        labels = {
            "customer_request": "درخواست احتمالی",
            "spam_candidate": "تبلیغ احتمالی",
            "needs_review": "نیازمند بررسی",
            "general": "عمومی",
            "empty": "خالی",
        }
        for item in self.eitaa_inbox.list_messages(review_status="unreviewed", limit=100):
            self.eitaa_tree.insert(
                "", "end", iid=str(item["id"]),
                values=(labels.get(item["category"], item["category"]),
                        item["sender"] or "نامشخص", item["body"][:240]),
            )

    def mark_eitaa_message_reviewed(self):
        selected = self.eitaa_tree.selection()
        if not selected:
            messagebox.showinfo("انتخاب پیام", "ابتدا یک پیام را از صندوق محلی انتخاب کن.", parent=self.root)
            return
        try:
            self.eitaa_inbox.mark_reviewed(int(selected[0]))
            self.refresh_eitaa_inbox()
        except ValueError as exc:
            messagebox.showerror("بازبینی پیام", str(exc), parent=self.root)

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
        if item["status"] != "pending":
            messagebox.showinfo("درخواست فعال نیست", "فقط درخواست‌های در انتظار قابل تصمیم‌گیری‌اند.", parent=self.root)
            return
        self._show_approval_popup(item)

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
        ttk.Label(body, text=f"مقصد دقیق: {item['destination']}", wraplength=700).pack(anchor="e", fill="x", pady=5)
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
        ttk.Label(body, text="تأیید فقط ثبت اجازه برای همین مقصد، متن و هش پیوست‌هاست؛ در این نسخه ارسال واقعی غیرفعال است.",
                  style="Muted.TLabel", wraplength=700).pack(anchor="e", fill="x", pady=5)
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=(12, 0))
        ttk.Button(controls, text="تأیید همین محتوا", style="Accent.TButton",
                   command=lambda: self._popup_decide(item["id"], "approved", window)).pack(side="right", padx=4)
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
        label = "تأیید" if decision == "approved" else "رد"
        if not messagebox.askyesno(label, f"مقصد:\n{item['destination']}\n\nمتن کامل:\n{item['message']}\n\n{label} شود؟",
                                   parent=window):
            return
        self.store.decide_approval(approval_id, decision)
        window.destroy()
        if decision == "approved":
            messagebox.showinfo("تأیید ثبت شد",
                                "تأیید برای همین نسخه ثبت شد؛ ارسال واقعی هنوز غیرفعال است.",
                                parent=self.root)
        self.refresh()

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

    def _build_groq_controls(self):
        panel = ttk.LabelFrame(self.ai_tab, text="اتصال API با کنترل حریم خصوصی", padding=12)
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
        self.root.update_idletasks()
        ok, detail = probe_ai_provider(self.ai_provider_id)
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        status = "پاسخ دریافت شد" if ok else "دسترسی تأیید نشد"
        self.ai_status.configure(
            text=f"{status} — {detail} — زمان آزمون: {stamp}. "
                 "این آزمون فقط دسترسی صفحه اصلی را می‌سنجد و VPN را تشخیص نمی‌دهد؛ "
                 "برای آزمون بدون فیلترشکن، خودت VPN را خاموش نگه دار."
        )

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

    def add_approval(self):
        destination = simpledialog.askstring("درخواست پیام", "مقصد دقیق (کانال یا مخاطب):", parent=self.root)
        if not destination:
            return
        message = simpledialog.askstring("متن پیام", "متن کامل پیام:", parent=self.root)
        if not message:
            return
        attachments = []
        if messagebox.askyesno("پیوست پیام", "آیا این پیام فایل پیوست دارد؟", parent=self.root):
            attachments = list(filedialog.askopenfilenames(parent=self.root, title="انتخاب پیوست‌ها"))
        try:
            self.store.add_approval(destination, message, attachments)
        except (ValueError, OSError) as exc:
            messagebox.showerror("خطا", str(exc), parent=self.root)
        self.refresh()

    def _selected_approval(self):
        selected = self.approval_tree.selection()
        if not selected:
            messagebox.showinfo("انتخاب درخواست", "ابتدا یک درخواست را انتخاب کن.", parent=self.root)
            return None
        return selected[0]

    def decide(self, decision: str):
        approval_id = self._selected_approval()
        if not approval_id:
            return
        item = next((x for x in self.store.list_approvals() if x["id"] == approval_id), None)
        if item is None or item["status"] != "pending":
            messagebox.showwarning("وضعیت درخواست", "این درخواست دیگر در انتظار تصمیم نیست.", parent=self.root)
            return
        label = "تأیید" if decision == "approved" else "رد"
        if not messagebox.askyesno(label, f"مقصد:\n{item['destination']}\n\nمتن کامل:\n{item['message']}\n\n{label} شود؟",
                                   parent=self.root):
            return
        self.store.decide_approval(approval_id, decision)
        if decision == "approved":
            messagebox.showinfo("ثبت شد", "تأیید ثبت شد؛ اما ارسال واقعی در این نسخه غیرفعال است.", parent=self.root)
        self.refresh()

    def edit_approval(self):
        approval_id = self._selected_approval()
        if approval_id:
            self.edit_approval_by_id(approval_id)

    def edit_approval_by_id(self, approval_id):
        item = next((x for x in self.store.list_approvals() if x["id"] == approval_id), None)
        if item is None or item["status"] != "pending":
            return
        destination = simpledialog.askstring("ویرایش مقصد", "مقصد:", initialvalue=item["destination"], parent=self.root)
        if not destination:
            return
        message = simpledialog.askstring("ویرایش متن", "متن کامل پیام:", initialvalue=item["message"], parent=self.root)
        if not message:
            return
        paths = [a["path"] for a in item.get("attachments", []) if a.get("path")]
        try:
            self.store.edit_approval(approval_id, destination, message, paths)
        except ValueError as exc:
            messagebox.showerror("ویرایش ناموفق", str(exc), parent=self.root)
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
                "بازکردن ChatGPT در Firefox ناموفق بود",
                self.browser.last_error or "Firefox نتوانست صفحه موردنظر را باز کند.",
                parent=self.root,
            )
        return False

    def refresh(self):
        tasks = self.store.list_tasks()
        mission_steps = self.missions.list_steps()
        approvals = self.store.list_approvals()
        self.task_count.configure(text=f"{len(tasks) + len(mission_steps)} فعالیت")

        self.approval_count.configure(text=f"{sum(x['status']=='pending' for x in approvals)}")
        for tree in (self.task_tree, self.approval_tree):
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
        for approval in approvals:
            self.approval_tree.insert("", "end", iid=approval["id"],
                                      values=(approval["status"], approval["destination"], approval["message"]))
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
