# Vitrin — local-first architecture baseline

## Source of truth
The business objective and acceptance baseline is «سند جامع شناخت مسئله و نیاز». The product is an AI-enabled operating system intended to help create and run the Vitrin business: market research, brand/content operations, lead and customer operations, approved offers, order assessment, project execution, QA, customer communications, analytics, reliability and future extensibility. Vitrin remains separate from Farast unless the owner explicitly authorizes a change.

The execution prompt library A-01..A-15/AUX is not the runtime engine. The bot's own capabilities and native workflows must be derived from the business objective and validated evidence.

## Confirmed owner environment and interaction
- Windows 10, 64-bit; Python 3.14.10 is already installed.
- No paid API, no Ollama/local LLM, and no paid subscription may be introduced without prior owner approval. Current spend limit is zero.
- Main product is a local Windows application with a Persian RTL interface.
- Browser access is through the owner's installed Firefox using one persistent dedicated profile named Vitrin-AI. The profile and its authenticated sessions stay on the owner's machine, outside Git.
- Eitaa Web is used only for the visible, owner-operated browser connection and limited diagnostics/public-channel context. Outbound channel publishing is a separate EitaaYar API integration; it is not an Eitaa Web session and does not provide private inbox access.
- The selected web AI provider is opened in the same persistent Firefox profile when the owner signs in. Do not read/export cookies, passwords, tokens, or private browser storage.
- Routine work must be controlled through the Vitrin UI, not CMD, PowerShell, GitHub, Notion, or provider dashboards.
- Local SQLite stores tasks, approvals, and audit events under %LOCALAPPDATA%\\VitrinAI, outside the repository.

## Explicit business/technical trade-offs

The source business brief prefers persistent/24-hour operation and low dependence on the owner's PC. The owner's later explicit decision selects a local Windows/Python/Firefox runtime. These requirements conflict: local orchestration and the authenticated Firefox profile cannot run while the PC is off or asleep. The current release must not claim 24/7 operation. A future always-on host would require a new explicit owner decision and a separate cost/privacy review.

ChatGPT Web is the manual, human-mediated AI path: Vitrin prepares a task-specific prompt, copies it to the clipboard, and opens the visible website; the owner submits it and imports the returned answer. Groq is an optional API path implemented behind four explicit gates (provider authorization, Free-tier/no-billing confirmation, ZDR confirmation, and U.S.-processing acceptance). Its key is stored locally with Windows DPAPI. API execution rejects private/customer-confidential data and has no paid-provider fallback. Neither path proves unattended autonomous execution. Provider account eligibility, actual ZDR configuration, current quota, regional reachability, and Persian output quality require owner-side verification; a landing-page probe is not an authenticated connection test.

## Runtime topology
1. Desktop UI — Python/Tkinter owner application; Persian RTL, no terminal needed for routine use.
2. Local coordinator — lightweight Python modules for task/workflow state, policy, persistence and integrations. A production scheduler and autonomous task runner are not yet implemented.
3. Firefox adapter — registers/uses the named Vitrin-AI profile through Firefox's documented profile command-line options and opens Eitaa Web / the ChatGPT Web. Browser automation beyond opening visible pages remains disabled pending platform/terms verification; never inspect browser secrets or private storage.
4. Free web AI handoff — mission prompts and supported attachment text are prepared locally, copied to the clipboard, and opened in the selected provider in the named Firefox profile. The owner manually submits the prompt and returns the answer. Vitrin stores the returned Markdown artifact and SHA-256 digest. The browser session and website output are never read or controlled programmatically.
5. Eitaa adapters — separate trust boundaries. Eitaa Web launches the owner's dedicated Firefox profile and provides presence-only diagnostics plus a public-channel HTML reader for public channels. EitaaYar provides outbound `getMe`, `sendMessage`, and `sendFile` calls using a locally DPAPI-encrypted token. Text/media publishing is gated by content QA, exact destination/content/media review, and a single-use schedule snapshot. Scheduled dispatch runs locally only while Vitrin is open; missed schedules expire after 15 minutes and ambiguous sends are never retried. Live authenticated delivery, destination permissions, and the owner's actual channel visibility have not been independently verified.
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
- Firefox profile registration/launcher for the named Vitrin-AI profile and Eitaa Web / ChatGPT Web;
- native 15-stage workflow registry, dependency gates, persisted states and audit events;
- UI screen for viewing workflow stages and recording stage transitions with evidence;
- Provider-selectable free web AI handoff screen with local prompt preparation, clipboard transfer, visible Firefox launch, manual response import, local reachability check and hash-verified Markdown delivery;
- a double-click Windows launcher;
- local business operations records and a manual, audited lead-to-project/QA workflow.

The current channel-content path includes a persistent channel profile; public-channel post reading with bounded pagination; public post analytics; source-linked inspiration; channel-specific public research; AI-assisted topic/content missions through the manual ChatGPT Web path or gated Groq API; local draft revisions and media assets; seven-point manual QA; a local editorial calendar; exact-payload EitaaYar text/media publishing; and owner-approved scheduled dispatch. The 15-stage workflow is predefined, not dynamic agent discovery. Static checks and AI review do not constitute independent factual or semantic QA.\n\nNot implemented or not verified: authenticated live Eitaa Web selector compatibility on the owner's account; private-channel reading; complete historical archive or authenticated analytics; multi-file albums; editing/deleting already-published posts; independent factual/semantic QA; live authenticated EitaaYar send acceptance on the owner's channel; reliable unattended execution while the PC is off/asleep; external notifications while the app is closed; and a production always-on host. Private inbox reading, private-message classification, personal replies, project intake, lead/order/project execution and customer messaging are outside the current owner-approved product scope. The cloud Worker/PWA scaffold is legacy exploration, not the selected runtime.

## Security and reliability
- Browser profile, session, cache and local database are outside Git.
- Never read or expose browser cookies, passwords, tokens or private storage.
- No credentials or API keys in Git, Notion or chat.
- Do not send customer PII to public research tools.
- Keep Vitrin and Farast products/data separate.
- Unknown permission, uncertain destination, unexpected UI behavior, changed payload or unresolved quality issue blocks the affected external action.
- Test every externally visible capability; do not claim operational readiness from code presence alone.
