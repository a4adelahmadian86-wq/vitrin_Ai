# Owner Interface Specification — Vitrin

Status: target UI requirements. The earlier PWA/Cloudflare deployment proposal is superseded by the owner's later explicit decision for a local Windows desktop product using Python and the persistent Firefox profile Vitrin-AI. The requirements below remain product goals where compatible.

## Current scope override — v0.3.68

This document originally described a broader business-operator product. The active owner-approved product is now the channel-content assistant only. Only channel management, channel content, content marketing and market research are selectable. Customer/order management, project execution, private inboxes and personal messages are not active navigation or execution features. Internal research, topic selection, drafting, QA and file preparation do not require approval; only the exact outbound channel publication requires explicit owner approval. v0.3.66 adds a dedicated one-click content-cycle action that moves from bounded public-channel analysis and research to a structured draft for review; it does not publish. The v0.3.66 importer rejects responses with multiple or duplicate structured-draft marker blocks.

The current implementation and release acceptance state are maintained in `docs/ROADMAP.md`, `docs/PRODUCT_AUTONOMY_SPEC.md` and `docs/EITAA_INBOX_IMPLEMENTATION.md`. The legacy navigation and workflows below are historical and must not be treated as active scope.

## v0.3.68 interaction and execution contract

The owner-approved navigation and screen layout remain in place; this release focuses on making controls responsive and the advertised workflow operational. Window sizing adapts to the available screen, long-running work shows live progress, duplicate start actions are disabled while a mission is running, and the owner can request cancellation.

ChatGPT Web is used through the visible Firefox profile, not an API. After the owner explicitly enables the one-time local consent in Settings, Vitrin can open the official ChatGPT page, verify that the Marionette session belongs to the Vitrin-AI profile, check for the visible composer, insert and submit the prepared mission prompt, and wait for the newly-created assistant response to stabilize before importing it as a draft. The owner signs in manually; Vitrin never reads cookies, passwords, browser storage or old conversation content. Only messages added after the recorded pre-send assistant-message count are considered for the current mission.

If login is required, the page structure is unsupported, the send control is missing, the response does not complete, or the browser profile cannot be verified, the app must fail closed, keep the mission, explain the blocker and preserve the manual clipboard/import fallback. A successful ChatGPT response is only a draft; only the exact final Eitaa channel publication requires owner approval. Live ChatGPT UI behavior must still be accepted on the owner's Windows machine because CI cannot validate the owner's authenticated session or current remote page markup.

For v0.3.66, Eitaa Web remains an owner-operated Firefox surface for login and limited public-page diagnostics. EitaaYar is the separate outbound channel-publication adapter only; it is not used for private messages or inbox access. Scheduling is blocked until a no-send check verifies the same configured public channel; verification is bound to the exact saved token fingerprint and settings generation and is rechecked immediately before both immediate and scheduled network sends. The local wall-clock time must be valid under the target date's system timezone rules. A successful no-send EitaaYar verification is tied to the exact saved token fingerprint and settings revision; after changing credentials or destination, the owner must verify again. Immediate sending, schedule creation and scheduled dispatch all enforce the same token-bound check. The latest preview EXE and exact verification evidence are recorded in `docs/ROADMAP.md`.

## Non-negotiable product rule

The owner must operate Vitrin through one Persian, responsive, installable application interface. The owner must not need to use CMD, PowerShell, Python commands, GitHub, Notion, databases, provider dashboards, or raw configuration files for routine operation.

Technical services and integrations belong behind the application. One-time account authorization or security confirmation may be required when a provider legally requires it, but it must be guided from the Vitrin interface wherever technically possible. The owner must never be asked to manage source code or server processes.

## Application form

The selected first product form is a lightweight local Windows desktop application:
- Persian-first, right-to-left interface.
- Python local coordinator and local SQLite persistence.
- Installed Firefox with the dedicated persistent profile named Vitrin-AI.
- Eitaa Web and ChatGPT Web are opened in that same Firefox profile.
- The owner signs in directly in Firefox; the application never reads cookies, passwords, tokens or private browser storage.
- Routine work is managed from the Vitrin application itself; no CMD, PowerShell, GitHub, Notion or provider dashboard is required.
- Keep integrations replaceable behind local adapters.

Cloud hosting/PWA is not the selected first-release architecture. Reconsidering it requires a new explicit owner decision.

## Main navigation

1. **خانه** — business status, today's work, pending owner decisions, important alerts, revenue/lead indicators, service health.
2. **دستیار ویترین** — conversational control surface for owner instructions, questions, status requests and work requests.
3. **کارها و پروژه‌ها** — active, queued, blocked and completed tasks; progress, artifacts, QA results and blocker explanations.
4. **محتوا** — research, editorial calendar, drafts, fact-checking evidence, media and publication queue.
5. **مخاطبان و مشتریان** — permitted inbound leads, customer context, qualification and follow-up drafts.
6. **سفارش‌ها و خدمات** — approved catalog, order intake, feasibility assessment, proposals, project delivery and customer status.
7. **محصولات** — candidate and approved digital/AI products; Vitrin/Farast separation must be enforced.
8. **تأییدها** — exact outbound messages and attachments awaiting approval, with Approve / Reject / Edit.
9. **گزارش‌ها** — audience, leads, conversion, sales, delivery quality, costs, model usage and operational health.
10. **تنظیمات و اتصال‌ها** — guided setup and status of AI, web research, Eitaa, storage, notifications, backup and security.
11. **مسیر تحقق هدف** — 15-stage business workflow, current stage, dependencies, evidence and acceptance gates.

## Approval UX

A pending outbound action must be unmistakable and persistent. Its detail view shows:
- action type;
- exact destination/account/channel;
- complete exact message;
- exact attachment list and previews;
- reason/context and relevant risk notes;
- Approve, Reject, Edit.

No message is sent by opening a notification or preview. Only the explicit Approve action authorizes the exact payload. Any edit invalidates prior approval. Pending requests remain until the owner responds.

## Owner workload

The interface should surface only decisions that genuinely require the owner. It must not ask the owner to approve internal research, routine prioritization, drafts, QA, or file creation. It must not ask the owner to make technical architecture choices.

The interface should explain issues in plain Persian and propose the best safe next step. Avoid technical stack traces and raw API errors; retain diagnostic details in protected system logs.

## Accessibility and trust

- Clear Persian labels and plain language.
- Never represent an untested capability as operational.
- Show last successful sync, last run, and service degradation clearly.
- Show estimated cost before any operation that could incur a charge; the default spend limit is zero.
- Distinguish verified customer work from conceptual demos.
- Keep audit history for approvals and external actions.
- Offer export and backup controls without requiring technical knowledge.

## Historical release acceptance criteria — superseded

The following broader customer/order requirements are retained only for traceability and are not active product acceptance criteria.

## Active channel-content release acceptance criteria

The UI is not accepted until the owner can, without a terminal or developer dashboard:
- sign in securely;
- see system health and current work;
- instruct the assistant in Persian;
- inspect tasks, artifacts and QA;
- review and approve/reject/edit an exact public channel post, with edits creating a new approval request;
- manage channel profile, content drafts, editorial calendar, media files and publication queue;
- configure and test an AI provider through a guided screen;
- configure EitaaYar for the exact public channel, perform a no-send verification, and review the permission state before any publication;
- see errors, usage limits, backups and recovery status;
- use the local Windows desktop app without opening a terminal or developer dashboard.

The app must not expose hidden developer configuration or require the owner to manipulate code, database records, environment variables, API payloads or shell commands.
