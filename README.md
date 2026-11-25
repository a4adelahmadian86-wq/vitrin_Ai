# Vitrin AI — دستیار تولید و مدیریت محتوای کانال

## نسخه در حال آماده‌سازی — v0.3.33 (دستیار محتوای کانال)

[Download Vitrin.exe](https://github.com/a4adelahmadian86-wq/vitrin_Ai/releases/download/v0.3.31/Vitrin.exe) · [Release notes](docs/RELEASE_NOTES_v0.3.31.md) · [Eitaa inbox implementation status](docs/EITAA_INBOX_IMPLEMENTATION.md) · [Iran free AI tools research](docs/IRAN_FREE_AI_TOOLS.md) · [Owner-machine smoke test](docs/OWNER_MACHINE_SMOKE_TEST.md) · [GitHub release](https://github.com/a4adelahmadian86-wq/vitrin_Ai/releases/tag/v0.3.31)


## دامنه فعلی محصول — تصمیم جدید مالک

این تصمیم جایگزین توصیف‌های قدیمی‌تر در ادامه README است. Vitrin دیگر برای اجرای پروژه، تحویل پروژه، بررسی پیام‌های خصوصی یا ارسال پیام به کاربران استفاده نمی‌شود. دامنه فعال فقط تولید و مدیریت محتوای کانال و کارهای وابسته است: ایده‌پردازی، تقویم محتوا، نگارش و بازنویسی پست، عنوان و هشتگ، تحقیق عمومی مرتبط با محتوا، بازاریابی محتوایی، کنترل کیفیت، کتابخانه پیش‌نویس و آماده‌سازی بسته انتشار.

حوزه‌های قابل شروع: مدیریت کانال، تولید محتوا، بازاریابی محتوایی و تحقیق بازار مرتبط. رکوردهای قدیمی در پایگاه داده حذف نمی‌شوند، اما در گردش کار جدید نمایش داده یا اجرا نمی‌شوند.

**وضعیت اتصال صادقانه:** باز کردن ChatGPT در Firefox اتصال خودکار نیست؛ ارسال پرامپت و واردکردن پاسخ همچنان دستی است. Groq فقط با کلید معتبر، چهار تأیید حریم خصوصی/طرح رایگان و آزمون زنده قابل استفاده است. ایتا در این نسخه فقط در مرورگر باز می‌شود؛ اتصال خودکار به کانال، خواندن آمار و انتشار پست هنوز پیاده‌سازی و آزموده نشده‌اند. هیچ‌یک از این موارد نباید به‌صورت اتصال فعال نمایش داده شود.

## Mission
The product is a focused Persian channel-content assistant. Its supported work is channel strategy, ideation, editorial planning, drafting, rewriting, public topic research, content marketing, quality review, draft history, and owner-approved publication preparation. Project delivery, private-message review, and direct user messaging are out of scope.

The problem/needs document is the business source of truth. Vitrin remains independent from Farast for now.

## Owner experience
The target product is a Persian RTL Windows desktop application. Routine use happens inside Vitrin; the owner should not need CMD, PowerShell, Python commands, GitHub, Notion, a database console or provider dashboards.

The application uses the user's existing Firefox installation and its native profile registry (`profiles.ini`). If the dedicated **Vitrin-AI** profile is missing, Vitrin creates it through Firefox's supported command-line option; the personal/default profile is left untouched. The selected profile is persisted locally and reused. Eitaa is accessed through Eitaa Web (https://web.eitaa.com/), not EitaaYar. The application does not read cookies, passwords, tokens or private browser storage.

## Current local foundation
- Single-file Windows desktop app: double-click `Vitrin.exe`; it is built with PyInstaller one-file mode and does not require extracting an application folder.
- Persian desktop shell with a redesigned light theme and mission-first command center. The home screen now has a primary «شروع» action defaulting to the whole-business scope, with a selector for narrower domains; repeated starts reuse an unfinished mission instead of duplicating it. The owner can still submit a custom project brief and optional local documents; internal task creation is not required.
- Local SQLite persistence under `%LOCALAPPDATA%\VitrinAI`, outside the repository.
- Native 15-stage S01–S15 workflow state engine with dependency/evidence gates, mapped to approved W-01–W-15 and A-01–A-15. Whole-business missions now use this same complete 15-stage sequence, with each stage's purpose, deliverable, dependencies, acceptance criteria and owner-decision gate included in the approved scope and its own model prompt. It supports audited revisions that reset dependent stages while preserving prior evidence.
- Local business record layer for market evidence, customer segments, candidate services, capability tests, leads, orders, proposals, projects/tasks, content drafts, QA reports and KPI snapshots. Selecting a customer segment and activating a tested service require explicit owner decisions; project QA requires completed tasks and output references.
- Business-operations workspace supports a manual, audited lead-to-project flow: market evidence, segments, capability tests, owner-activated offers, leads, orders, proposals, customer-acceptance evidence, projects/tasks, QA and KPI. Project QA is blocked until all tasks have output references.
- Mission intake persists owner goals, selected scope, work packages and local document copies with SHA-256 manifests. The zero-cost AI path prepares a mission-specific prompt, copies it to the clipboard and opens ChatGPT Web in the persistent Firefox profile. The owner submits the prompt in the visible website, then pastes the returned answer into Vitrin for a versioned Markdown delivery. TXT/Markdown/CSV/JSON/YAML/XML/HTML and DOCX attachments are hash-verified; unsupported formats fail closed. Owner feedback creates a linked revision that includes the previous delivery and original documents. This is a human-mediated web handoff, not unattended AI execution.
- Exact-message approval records; editing creates a new pending request.
- In-app approval popup while Vitrin is open; closing it is not approval and the request remains pending.
- Attachment payloads bind to SHA-256 hashes of file bytes and can be re-verified before a future send.
- Verified SQLite backups are created manually, on normal exit and on a configurable schedule while Vitrin is open (default 24 hours); latest 20 are retained. On startup, an integrity failure triggers an owner-selected, validated snapshot recovery path that preserves the corrupt database and its WAL/SHM sidecars. The schedule can be toggled and set from 1 to 720 hours.
- Firefox profile discovery, isolated Vitrin-AI profile bootstrap, native Profile Manager launch, owner-selected profile persistence, and launcher for Eitaa Web and selected free web AI providers. An experimental, owner-triggered Firefox Marionette reader can snapshot candidate visible messages into a local deduplicated inbox. Before the first ingestion in each app version, the owner must compare a local sample of conversation, sender, time and text and explicitly approve; declining stores nothing. The reader still covers only the visible page, and selectors require live owner validation.
- ChatGPT Web remains a manual handoff. A Groq Free API pilot is available behind four explicit owner consent gates; its API key is encrypted with Windows DPAPI and kept outside Git/SQLite. The adapter rejects private/customer-private and confidential data, uses GPT-OSS 120B as the provisional primary model, and keeps Qwen 3.8 Preview evaluation-only. A queued mission without attachments can run as sequential Groq stages after the owner reviews and approves the full mission scope and data-flow manifest. Whole-business scope runs the complete 15-stage S01–S15 specialist workflow. Before the Groq approval preview, Vitrin opens the isolated Vitrin-AI Firefox profile, collects one visible DuckDuckGo result per query and attempts to capture the rendered text of at most two public HTTPS result pages. Page text, title, final URL, query and observation time are stored per mission, shown in the exact approval manifest and passed to S02; any source change invalidates the approval hash. Captured text is only an observation of what Firefox rendered, not independent fact-checking, source authenticity, currentness or proof of demand. The page contents are treated as untrusted input; embedded instructions are not followed. If collection fails, old records are cleared; if persistence fails, AI execution stops to prevent stale evidence from being sent. No private messages, browser secrets, attachments or external actions are accessed. The sequential executor remains resumable, limits each stage to two attempts and labels its outputs as AI-generated and unverified. Each stage now stores a deterministic static quality-check report; S02 is blocked if it cites URLs outside the exact mission-approved Firefox source set. S14 remains owner-review-required, and no static check is presented as independent fact-checking or semantic QA. Before a completed stage is reused downstream or assembled into the final delivery, its stored artifact is re-read and its SHA-256 is verified; missing, unreadable or modified artifacts stop the mission rather than being silently skipped. Public-page navigation now validates hostnames and DNS answers before opening a page, rejects private/reserved addresses and rechecks the final URL after redirects; redirect following itself happens inside Firefox before the final URL can be checked. Eitaa inbox/channel reading, outbound actions, independent QA and unattended 24/7 execution remain unavailable. Live Firefox owner-machine acceptance, Groq account, ZDR setting, Free-tier status, network reachability and Persian quality result have not yet been verified.
- W02 desk research contains 63 evidence records, including 50 buyer-side project records across RGB, Karlancer and ParsCoders; the CSV is imported into the local evidence store on first startup and can be re-synced from the operations tab. This is not proof of payment or field-validated demand.
- No outbound Eitaa messages are sent. The experimental reader only inspects visible message-like DOM nodes in the currently open Eitaa Web page; it is not a verified all-inbox or channel reader.

## Verified engineering status
- v0.3.25: Linux CI tests passed; Windows test suite and PyInstaller one-file packaging passed. The first-ingestion approval helper has automated coverage. Live Eitaa DOM correctness and the actual authenticated Firefox session still require owner-machine acceptance.
- The exact executable size and SHA-256 digest are published in the GitHub Release metadata.
- Automated CI does not replace the required owner-machine acceptance test for Firefox profile isolation, the authenticated Eitaa session, and actual GUI behavior. Eitaa DOM selectors remain unverified until the owner compares extracted records with a harmless live test conversation.

## Not yet operational
Full autonomous business operation, scheduled source discovery, model-driven specialist delegation, independent verification of captured source pages, verified Eitaa private-message ingestion, channel enumeration/reading, outbound Eitaa transport, external notifications while the app is closed, autonomous customer/order execution, independent automated QA and unattended scheduling remain to be built and tested. The Groq path is a sequential, resumable multi-stage mission executor. The Start control can dispatch through it when all provider/privacy gates are ready; otherwise it uses the existing manual ChatGPT Web handoff. This is not yet a multi-agent orchestrator or verified research/browser agent. The current free ChatGPT Web handoff prepares the prompt, copies it to the clipboard and opens the page; the owner still submits the prompt and imports the response. Vitrin does not programmatically extract ChatGPT output or operate external accounts. The current order-to-project workflow is manual and does not execute customer work autonomously. Scheduled backups run only while Vitrin is open. Local operation stops when the PC is off or asleep; it cannot meet a 24/7 requirement in that state. The prior Cloudflare Worker/PWA files are retained as legacy exploration, not the chosen runtime.

## Constraints
- Windows 10 64-bit; Python 3.14.10 is already installed.
- Zero budget: no paid API, paid model, paid hosting, subscription, billing setup or paid fallback.
- No Ollama/local LLM.
- Prompt library A-01..A-15/AUX is not the bot's runtime engine.
- No outbound Eitaa message (including channel publication) without explicit approval of the exact destination, message and attachment hashes.
- No payment/transfer automation in the initial release.
- Never store browser profiles, credentials, customer conversations or runtime state in Git.

## Development
Python >=3.11. Run tests with `python -m pytest`. The source launcher is `start_vitrin.bat`; routine owner use is through the portable desktop app, not a terminal.

## Reference documents
The mirrored project source documents are maintained in [docs/reference](docs/reference/README.md):
- [Current owner decisions and precedence](docs/reference/DECISIONS.md)
- [Problem and needs](docs/reference/شناخت-مسئله.md)
- [Approved specialist workflow and AI execution blueprint](docs/reference/سند-ورک‌فلوی-متخصص-و-نقشه-اجرای-هوشمند.md)
- [W01 project baseline](docs/reference/W01_Project_Baseline.md)
- [W02 market research](docs/reference/W02_Market_Research.md)
- [W02 evidence dataset](docs/reference/W02_Market_Evidence.csv)
- [Workflow stage crosswalk](docs/reference/WORKFLOW_STAGE_CROSSWALK.md)
- [Execution prompt library (archive only)](docs/reference/Vitrin_Complete_Execution_Prompt_Library.md)

The final approved specialist workflow was recovered from the project Library and is now versioned in GitHub. The separate architect prompt/template is retained as a distinct reference.


## Business planning drafts
- [W03 customer-segment analysis](docs/reference/W03_Customer_Segment_Analysis.md) — prioritizes a narrow hypothesis for validation, not a final business selection.
- [W04 demand-validation plan](docs/reference/W04_Demand_Validation_Plan.md) — interview plan only; no outreach has been sent.
- [W05 value proposition draft](docs/reference/W05_Value_Proposition_Draft.md) and [W06 service design](docs/reference/W06_Service_Design_Draft.md) — not approved offers, no pricing or sales promises.

- [W07 capability test plan](docs/reference/W07_AI_Capability_Test_Plan.md) — local AI/video execution is not yet validated.
- [W07 synthetic content sample](docs/reference/W07_Sample_Content_Package.md) — internal text-only test, not a customer deliverable.

W03–W07 are planning/test drafts only: no owner-selected segment, no customer outreach, no activated offer, no pricing commitment, and W07 is not passed.


## Next product milestone — autonomous operation

The approved owner-first direction and acceptance criteria are documented in [PRODUCT_AUTONOMY_SPEC.md](docs/PRODUCT_AUTONOMY_SPEC.md). The command center supports selecting multiple business domains before starting; the whole-business scope takes precedence to avoid duplicate overlapping runs. Groq can now execute a queued, attachment-free mission after per-mission public-data confirmation. Full autonomous orchestration remains incomplete and is never represented as completed work.
