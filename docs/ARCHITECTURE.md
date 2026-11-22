# Vitrin — local-first architecture baseline

## Source of truth
The business objective and acceptance baseline is «سند جامع شناخت مسئله و نیاز». The product is an AI-enabled operating system intended to help create and run the Vitrin business: market research, brand/content operations, lead and customer operations, approved offers, order assessment, project execution, QA, customer communications, analytics, reliability and future extensibility. Vitrin remains separate from Farast unless the owner explicitly authorizes a change.

The execution prompt library A-01..A-15/AUX is not the runtime engine. The bot's own capabilities and native workflows must be derived from the business objective and validated evidence.

## Confirmed owner environment and interaction
- Windows 10, 64-bit; Python 3.14.10 is already installed.
- No paid API, no Ollama/local LLM, and no paid subscription may be introduced without prior owner approval. Current spend limit is zero.
- Main product is a local Windows application with a Persian RTL interface.
- Browser access is through the owner's installed Firefox using one persistent dedicated profile named Vitrin-AI. The profile and its authenticated sessions stay on the owner's machine, outside Git.
- Eitaa is accessed through Eitaa Web (https://web.eitaa.com/), not EitaaYar.
- ChatGPT web is opened in the same persistent Firefox profile when the owner signs in. Do not read/export cookies, passwords, tokens, or private browser storage.
- Routine work must be controlled through the Vitrin UI, not CMD, PowerShell, GitHub, Notion, or provider dashboards.
- Local SQLite stores tasks, approvals, and audit events under %LOCALAPPDATA%\\VitrinAI, outside the repository.

## Explicit business/technical trade-offs

The source business brief prefers persistent/24-hour operation and low dependence on the owner's PC. The owner's later explicit decision selects a local Windows/Python/Firefox runtime. These requirements conflict: local orchestration and the authenticated Firefox profile cannot run while the PC is off or asleep. The current release must not claim 24/7 operation. A future always-on host would require a new explicit owner decision and a separate cost/privacy review.

ChatGPT Web is available only as a visible, human-operated browser surface. Current OpenAI Terms prohibit programmatic extraction of Output, so no unattended ChatGPT Web adapter will be built. No zero-cost, privacy-acceptable AI execution provider has yet been selected.

## Runtime topology
1. Desktop UI — Python/Tkinter owner application; Persian RTL, no terminal needed for routine use.
2. Local coordinator — lightweight Python modules for task/workflow state, policy, persistence and integrations. A production scheduler and autonomous task runner are not yet implemented.
3. Firefox adapter — registers/uses the named Vitrin-AI profile through Firefox's documented profile command-line options and opens Eitaa Web / ChatGPT Web. Browser automation beyond opening visible pages remains disabled pending platform/terms verification; never inspect browser secrets or private storage.
4. AI execution adapters — a Groq Free Plan client, Windows DPAPI secret store and owner-facing setup screen exist in code, but are disabled until the owner explicitly authorizes Groq, confirms the account remains Free, enables Zero Data Retention, accepts U.S. processing, and adds a key through the local UI. The UI is implemented; owner consent and live account setup are pending. No API request has been made. ChatGPT Web remains human-operated only, not an API entitlement.
5. Eitaa adapter — unresolved. Eitaa Web is the selected target; EitaaYar is excluded. Receiving, sending, channel permissions, UI behavior, session reliability and platform terms must be tested before enabling any external action.
6. Local durable state — SQLite, plus managed files under %LOCALAPPDATA%\\VitrinAI. Manual, normal-exit and configurable scheduled SQLite backups (default 24 hours, 1–720 hour interval) run while the app is open, with integrity checks and 20-copy retention; guided restore with a pre-restore safety snapshot and schema/integrity validation is implemented. Crash recovery and startup recovery remain open.

## Outbound approval policy
No real outbound message or publication may be sent without explicit owner approval of the exact destination, complete text and attachments. Approval is single-use, hash-bound, and invalidated by any edit. Silence, delay, closing the approval window, or restart is never approval. Pending requests persist. Internal research, planning, drafting, file creation, QA and routine prioritization do not require approval. Financial payments/transfers and other irreversible financial actions are outside the first release.

The desktop home screen is now mission-first: the owner selects a business scope (whole business, personal-message review, channel management, or channel-content production) or submits a custom project brief with optional documents. Mission briefs and file copies are stored locally with SHA-256 manifests and a deterministic initial outline. The task list is a read-only activity view; the owner is not expected to manually create or dispatch internal tasks. Every mission remains `waiting_for_executor` until an approved model and tested execution tools are integrated. This is mission intake and planning scaffolding, not autonomous execution. The desktop also uses a light visual theme.

The current desktop foundation can create and persist tasks, exact-payload approval records, and structured business records. The bundled W02 v0.3 CSV is imported idempotently into local SQLite on first startup (63 stable evidence IDs), with a manual re-sync action and a dashboard summary. Content drafts can be source-linked and reviewed with a seven-point manual QA checklist (source/claim verification, factual accuracy, media/font rights, privacy/consent, brand voice, proofreading/formatting and platform policy). A draft is marked passed only when all checks pass; each review is stored as a separate record. The native 15-stage S01–S15 workflow engine stores stage state, dependencies, acceptance evidence and an audit trail. A separate manual operations layer records market evidence, customer segments, capability tests, owner-activated service offers, leads, orders, feasibility decisions, proposal drafts, customer-acceptance evidence, projects/tasks, output references, QA and KPI snapshots. Deterministic gates block order qualification without a tested/owner-activated offer, project creation without customer acceptance, and QA completion without completed tasks and output references. These workflows are manually operated; they do not perform autonomous AI work. Approving a message record does not send it; the Eitaa transport remains disabled until a separate tested adapter is accepted.

## Status
The first local desktop foundation now includes:
- Persian desktop shell and dashboard;
- local SQLite task records with an audited lifecycle, evidence-required completion/block/cancel/reopen, and safe migration of existing databases;
- persistent exact-message approval records, single-use decisions, and an in-app approval popup polled while the desktop app is open;
- attachment manifests bound to SHA-256 of file bytes, with payload re-verification before any future transport;
- verified local SQLite backup snapshots on demand and normal exit, retaining the latest 20 copies;
- edit-as-new-request behavior;
- Firefox profile registration/launcher for the named Vitrin-AI profile and Eitaa Web / ChatGPT Web;
- native 15-stage workflow registry, dependency gates, persisted states and audit events;
- UI screen for viewing workflow stages and recording stage transitions with evidence;
- AI-provider setup screen with four explicit consent flags, masked API-key entry, DPAPI encryption and a manually triggered test request;
- a double-click Windows launcher;
- local business operations records and a manual, audited lead-to-project/QA workflow.

The first internal mission executor is now implemented behind the existing owner-consented Groq adapter: when all four consent flags, encrypted API key and a successful connection test are present, a newly submitted business/project mission is dispatched in a background thread, reads hash-verified TXT/Markdown/CSV/JSON/YAML/XML/HTML and DOCX attachments, asks the model for a Persian internal deliverable, saves a versioned Markdown artifact under %LOCALAPPDATA%\\VitrinAI\\deliveries, and records truthful run/event/step states. Unsupported attachment formats fail closed. The executor has no browser, Eitaa, publication, messaging, payment or other external-action tools; it is a first bounded internal execution slice, not yet a general autonomous business operator.\n\nNot yet implemented: AI-driven multi-agent decomposition and independently executed specialist work packages, permission-checked tool registry, scheduled source discovery, automatic retries/recovery, project revision cycles, artifact QA beyond minimum-output checks, (the Groq adapter is disabled pending owner consent), permitted browser interaction beyond launching visible pages, automated market research, automated research-to-content workflow, content calendar/media management, content publication, independent automated QA, inbound Eitaa reading, Eitaa sending, autonomous lead/order/project execution, independent automated QA, artifact versioning, attachment-selection/review UI enhancements, external push notifications while the app is closed, and unattended scheduling. The 15-stage engine plus manual operations layer is not an autonomous AI orchestrator. The cloud Worker/PWA scaffold is legacy exploration and is not the selected runtime.

## Security and reliability
- Browser profile, session, cache and local database are outside Git.
- Never read or expose browser cookies, passwords, tokens or private storage.
- No credentials or API keys in Git, Notion or chat.
- Do not send customer PII to public research tools.
- Keep Vitrin and Farast products/data separate.
- Unknown permission, uncertain destination, unexpected UI behavior, changed payload or unresolved quality issue blocks the affected external action.
- Test every externally visible capability; do not claim operational readiness from code presence alone.
