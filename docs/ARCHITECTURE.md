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
- The selected web AI provider is opened in the same persistent Firefox profile when the owner signs in. Do not read/export cookies, passwords, tokens, or private browser storage.
- Routine work must be controlled through the Vitrin UI, not CMD, PowerShell, GitHub, Notion, or provider dashboards.
- Local SQLite stores tasks, approvals, and audit events under %LOCALAPPDATA%\\VitrinAI, outside the repository.

## Explicit business/technical trade-offs

The source business brief prefers persistent/24-hour operation and low dependence on the owner's PC. The owner's later explicit decision selects a local Windows/Python/Firefox runtime. These requirements conflict: local orchestration and the authenticated Firefox profile cannot run while the PC is off or asleep. The current release must not claim 24/7 operation. A future always-on host would require a new explicit owner decision and a separate cost/privacy review.

Free web chat providers designed for Iranian users are the selected zero-cost AI surface. 1xAi is the default because it has a browser-based chat page, three daily trial messages and a recurring monthly free-chat allowance; Afarin AI is an alternative with a 3-hour and weekly free usage cap. Neither is treated as a free permanent API. Vitrin prepares a task-specific prompt, copies it to the clipboard, and opens the selected visible site in the persistent Firefox profile. The owner sends the prompt and imports the returned answer. No API, API key, paid provider, cookie access, DOM scraping, or programmatic extraction is used. This is a human-mediated handoff, not unattended execution. Provider access is not claimed verified until the owner runs the local network probe with VPN off. Direct ChatGPT/OpenAI use is not the Iran default because Iran is absent from the official supported-country list.

## Runtime topology
1. Desktop UI — Python/Tkinter owner application; Persian RTL, no terminal needed for routine use.
2. Local coordinator — lightweight Python modules for task/workflow state, policy, persistence and integrations. A production scheduler and autonomous task runner are not yet implemented.
3. Firefox adapter — registers/uses the named Vitrin-AI profile through Firefox's documented profile command-line options and opens Eitaa Web / the selected free web AI provider. Browser automation beyond opening visible pages remains disabled pending platform/terms verification; never inspect browser secrets or private storage.
4. Free web AI handoff — mission prompts and supported attachment text are prepared locally, copied to the clipboard, and opened in the selected provider in the named Firefox profile. The owner manually submits the prompt and returns the answer. Vitrin stores the returned Markdown artifact and SHA-256 digest. The browser session and website output are never read or controlled programmatically.
5. Eitaa adapter — unresolved. Eitaa Web is the selected target; EitaaYar is excluded. Receiving, sending, channel permissions, UI behavior, session reliability and platform terms must be tested before enabling any external action.
6. Local durable state — SQLite, plus managed files under %LOCALAPPDATA%\\VitrinAI. Manual, normal-exit and configurable scheduled SQLite backups (default 24 hours, 1–720 hour interval) run while the app is open, with integrity checks and 20-copy retention; guided restore with a pre-restore safety snapshot and schema/integrity validation is implemented. Crash recovery and startup recovery remain open.

## Outbound approval policy
No real outbound message or publication may be sent without explicit owner approval of the exact destination, complete text and attachments. Approval is single-use, hash-bound, and invalidated by any edit. Silence, delay, closing the approval window, or restart is never approval. Pending requests persist. Internal research, planning, drafting, file creation, QA and routine prioritization do not require approval. Financial payments/transfers and other irreversible financial actions are outside the first release.

The desktop home screen is now mission-first: the owner selects a business scope (whole business, personal-message review, channel management, or channel-content production) or submits a custom project brief with optional documents. Mission briefs and file copies are stored locally with SHA-256 manifests and a deterministic initial outline. The task list is a read-only activity view; the owner is not expected to manually create or dispatch internal tasks. Missions move from `waiting_for_executor` to `waiting_for_web_response` when a prompt is prepared; the owner manually submits it to the selected provider and imports the response. This is a web handoff workflow, not autonomous execution. The desktop also uses a light visual theme.

The current desktop foundation can create and persist tasks, exact-payload approval records, and structured business records. The bundled W02 v0.3 CSV is imported idempotently into local SQLite on first startup (63 stable evidence IDs), with a manual re-sync action and a dashboard summary. Content drafts can be source-linked and reviewed with a seven-point manual QA checklist (source/claim verification, factual accuracy, media/font rights, privacy/consent, brand voice, proofreading/formatting and platform policy). A draft is marked passed only when all checks pass; each review is stored as a separate record. The native 15-stage S01–S15 workflow engine stores stage state, dependencies, acceptance evidence and an audit trail. A separate manual operations layer records market evidence, customer segments, capability tests, owner-activated service offers, leads, orders, feasibility decisions, proposal drafts, customer-acceptance evidence, projects/tasks, output references, QA and KPI snapshots. Deterministic gates block order qualification without a tested/owner-activated offer, project creation without customer acceptance, and QA completion without completed tasks and output references. These workflows are manually operated; they do not perform autonomous AI work. Approving a message record does not send it; the Eitaa transport remains disabled until a separate tested adapter is accepted.

## Status
The first local desktop foundation now includes:
- Persian desktop shell and dashboard;
- local SQLite task records with an audited lifecycle, evidence-required completion/block/cancel/reopen, and safe migration of existing databases;
- persistent exact-message approval records, single-use decisions, and an in-app approval popup polled while the desktop app is open;
- attachment manifests bound to SHA-256 of file bytes, with payload re-verification before any future transport;
- verified local SQLite backup snapshots on demand and normal exit, retaining the latest 20 copies;
- edit-as-new-request behavior;
- Firefox profile registration/launcher for the named Vitrin-AI profile and Eitaa Web / selected free web AI providers;
- native 15-stage workflow registry, dependency gates, persisted states and audit events;
- UI screen for viewing workflow stages and recording stage transitions with evidence;
- Provider-selectable free web AI handoff screen with local prompt preparation, clipboard transfer, visible Firefox launch, manual response import, local reachability check and hash-verified Markdown delivery;
- a double-click Windows launcher;
- local business operations records and a manual, audited lead-to-project/QA workflow.

The free web AI handoff prepares a mission prompt from the saved brief, internal outline and hash-verified TXT/Markdown/CSV/JSON/YAML/XML/HTML/DOCX attachments. The owner submits the prompt through the visible website and imports the answer; Vitrin saves a versioned Markdown artifact under %LOCALAPPDATA%\\VitrinAI\\deliveries and records the run/event/step state. Unsupported attachment formats fail closed. No web automation, scraping, API call, Eitaa action, publication, message sending, payment or other external action is performed.\n\nNot yet implemented: AI-driven multi-agent decomposition and independently executed specialist work packages, permission-checked tool registry, scheduled source discovery, automatic retries/recovery, project revision cycles, artifact QA beyond minimum-output checks, permitted browser interaction beyond launching visible pages, automated market research, automated research-to-content workflow, content calendar/media management, content publication, independent automated QA, inbound Eitaa reading, Eitaa sending, autonomous lead/order/project execution, independent automated QA, artifact versioning, attachment-selection/review UI enhancements, external push notifications while the app is closed, and unattended scheduling. The 15-stage engine plus manual operations layer is not an autonomous AI orchestrator. The cloud Worker/PWA scaffold is legacy exploration and is not the selected runtime.

## Security and reliability
- Browser profile, session, cache and local database are outside Git.
- Never read or expose browser cookies, passwords, tokens or private storage.
- No credentials or API keys in Git, Notion or chat.
- Do not send customer PII to public research tools.
- Keep Vitrin and Farast products/data separate.
- Unknown permission, uncertain destination, unexpected UI behavior, changed payload or unresolved quality issue blocks the affected external action.
- Test every externally visible capability; do not claim operational readiness from code presence alone.
