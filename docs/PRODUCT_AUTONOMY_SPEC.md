# Vitrin AI — Channel Content Assistant
## Current owner-approved product scope (2026-12-04; v0.3.66)

This section supersedes every conflicting earlier requirement in this document, including whole-business execution, project delivery, private-message review, and customer messaging.

Vitrin is now exclusively a Persian channel-content and channel-growth assistant. It must not create, execute, or expose project-delivery missions, private inbox review, personal replies, or direct messages to users.

Supported owner-facing work:
- Channel content strategy and topic discovery;
- Audience-aware content ideation and editorial calendar;
- Post, caption, title, hashtag, and format drafting;
- Rewriting, tone adaptation, proofreading, and content quality review;
- Public-source topic and competitor research relevant to channel content;
- One-click channel content cycle: bounded public snapshot, observed-view analytics, lexical content-pillar coverage, public research, topic prioritization and structured draft preparation with provenance-membership validation;
- Structured draft import accepts exactly one marker pair and rejects multiple/duplicate blocks;
- Content campaign planning and organic audience-growth recommendations;
- Draft library, revision history, publication queue, and channel performance reporting when a verified read-only channel integration exists;
- Preparing a publication package and requesting exact owner approval before any external publication.

The only selectable mission scopes are `channel_management`, `channel_content`, `marketing`, and `market_research`. A new mission in any other scope must be rejected by the core domain layer, not merely hidden in the interface. Existing historical records are preserved locally but hidden from the channel-content activity view.

## Connection truthfulness — reconciled with v0.3.66
- ChatGPT Web is a manual handoff, not an application connection: Vitrin may open the site and prepare a prompt, but the owner submits it and imports the response.
- Groq API is optional and remains locked behind explicit privacy, Free-tier, Zero Data Retention and U.S.-processing consent. A successful landing-page probe is not an API quality benchmark.
- Firefox Eitaa Web diagnostics are presence/metadata-only; the separate public reader retrieves bounded public-channel posts only. No private inbox or authenticated-only analytics are read.
- Eitaa and ChatGPT Web navigation reuse the selected Firefox session only after Marionette reports the exact configured profile path. Public research uses a fixed DNS-pinned HTTPS search endpoint and does not navigate Firefox to search-result pages.
- The EitaaYar adapter supports exact-payload owner-approved immediate and scheduled channel publication. Live authenticated delivery and public visibility on the owner's channel remain unverified until the owner-machine smoke test.
- The interface must never label a browser launch, profile selection, or HTTP landing-page probe as a successful authenticated integration.
- No private messages, user-to-user replies, project execution, payments, or customer/order workflows are in the active product.

**Status:** Current implementation boundary for v0.3.61. The remaining sections below are historical design context and are not active scope or runtime claims; the current roadmap and Eitaa boundary document take precedence. The active implementation binds no-send channel verification to the exact token fingerprint and settings generation, invalidates it after token/channel changes, and rechecks it immediately before immediate and scheduled sends. It resolves local schedule times using the operating system's target-date timezone rules, rejecting nonexistent or ambiguous daylight-saving times.

## 1. Product principle

Vitrin is an autonomous business operator and project executor, not a task manager that requires the owner to define, decompose, assign, and dispatch work.

The owner's normal interaction is limited to:
- Start the whole-business operating cycle; or
- Select one or more business domains and start those domains; or
- Submit a project brief and optional reference files, then review the delivered result and request revisions.

Vitrin discovers work from available evidence and connected sources, plans it, delegates it to specialist agents, executes permitted actions, verifies outputs, records evidence, and reports exceptions. Internal task decomposition and assignment are Vitrin's responsibility. The owner-facing task list is an activity/audit view, not an input form.

Never present an intake record, generated outline, queued job, or proposed plan as completed execution. Every work item must expose truthful states such as queued, running, waiting for owner approval, blocked, failed, completed, and delivered.

## 2. Home screen and visual experience

- Persian-first, RTL, polished light theme. Do not revert to the former dark dashboard.
- The home screen is a command center, not a task-entry form.
- A prominent primary **Start** action starts the autonomous whole-business cycle using the saved operating policy and available sources.
- Secondary controls allow the owner to choose a narrower scope before starting.
- Show current operating state, last run, active work, pending approvals, blockers, and recent deliverables without requiring the owner to create tasks.
- Keep the interface calm, modern, visually coherent, and easy to scan; use clear hierarchy, restrained color, generous spacing, meaningful icons, and responsive cards.
- Do not make the owner configure technical agents, prompts, tools, or internal work packages during normal use.

## 3. Operating modes

### 3.1 Autonomous business mode (default)

A single Start action initiates a run. The orchestrator should:
1. Load saved business goals, policies, prior decisions, operating context, and run history.
2. Check the availability and health of configured sources and tools.
3. Discover new work from current business state and permitted sources; do not wait for manually created tasks.
4. Prioritize work by business value, urgency, dependencies, confidence, risk, and available capability.
5. Decompose work into internal work packages and assign specialist agents automatically.
6. Execute independent internal work in parallel where safe.
7. Verify factual claims, artifacts, and task completion against explicit acceptance criteria.
8. Persist evidence, decisions, outputs, failures, and provenance.
9. Continue safe internal work while external-message approvals are pending.
10. Present the owner with concise outcomes, exceptions, and only the decisions that genuinely require the owner.

The run must be resumable and idempotent where practical. Repeated Start clicks must not duplicate messages, projects, or other side effects. Provide pause/resume/stop controls, but do not make these prerequisites for routine operation.

### 3.2 Scoped business run

The owner can start all domains or only selected domains. Initial scopes:
- Personal messages: inspect and classify incoming private messages; draft suggested replies; identify urgent items.
- Channel operations: inspect channel state and incoming interactions; prepare channel operations and publication candidates.
- Channel content production: research topics, create content drafts/assets, run editorial and factual QA, and queue publication candidates.
- Marketing and audience growth.
- Sales, leads, and order assessment.
- Customer operations.
- Projects and delivery.
- Market research and opportunity discovery.
- Whole-business operation.

Scope selection controls which domains are discovered and executed in that run; it does not ask the owner to write tasks. Shared prerequisites and safety checks still apply. A narrow run must not silently execute unrelated domains.

For messaging scopes, reading/classification/drafting are internal actions. Any outbound Eitaa message or channel publication requires exact-payload owner approval as described in section 5.

### 3.3 Dedicated project-execution mode

Provide a separate project intake that asks only for:
- A plain-language description of the desired outcome; and
- Optional supporting files/documents.

Do not require the owner to prepare a work breakdown, technical specification, task list, role assignments, or project plan. The agent must infer these from the brief and files, identify ambiguities, and ask a question only when a missing fact is truly blocking or a consequential decision cannot safely be inferred.

The project agent must:
1. Ingest, index, and preserve supplied files locally with integrity hashes.
2. Extract requirements, constraints, deliverables, and acceptance criteria.
3. Build and maintain its own execution plan and specialist assignments.
4. Inspect the existing project/repository/environment before changing anything.
5. Execute work through available, permission-checked tools.
6. Run relevant tests and independent checks where possible.
7. Produce usable deliverables and a clear handoff report.
8. Track defects and owner feedback as revision requests, not as unrelated new projects.
9. Make requested corrections, rerun affected checks, and provide a revised delivery.
10. Preserve version history and explain any unresolved limitation honestly.

The owner experience is iterative: describe → agent executes → agent delivers → owner gives feedback → agent revises. The agent should not ask the owner to approve every internal step.

## 4. Autonomy and owner involvement

Default to autonomous internal work. Owner involvement is limited to:
- Exact approval for outbound Eitaa messages/publications.
- Decisions explicitly reserved to the owner by existing business policy (for example activating a new offer/service or selecting a customer segment where required).
- Financial, contractual, irreversible, privacy-sensitive, or high-impact decisions outside the agent's delegated authority.
- Truly blocking ambiguities that cannot be resolved from project materials or trusted sources.

Do not convert ordinary internal planning, research, drafting, QA, file creation, or task assignment into approval requests.

## 5. Mandatory external communication gate

No outbound Eitaa message may be sent until the owner approves the exact:
- Destination/account/channel;
- Complete message text; and
- Attachments, each bound to the hash of its exact bytes.

A change to destination, text, or attachment requires a new approval. Silence, dismissal, or closing the application is not approval. Create the approval request immediately when needed. Internal work continues while it is pending.

Actual Eitaa transport remains disabled until its adapter has passed an owner-account smoke test and the owner explicitly activates it. An in-app pending request does not imply that an external notification was delivered.

## 6. Financial and high-impact boundaries

No automated payments, transfers, purchases, financial commitments, or other irreversible financial actions in the initial release. Approval to send a message is not approval to take a financial action. Never accept an order beyond demonstrated capability or uncertain quality; follow the current policy and decline politely where appropriate.

## 7. Runtime truthfulness and capability gates

The autonomous runtime is not considered operational merely because mission intake, an outline, or a database record exists. Each connector/tool must have:
- An explicit capability declaration;
- Least-privilege access;
- A tested adapter and failure handling;
- Audit logging and evidence capture;
- Clear disabled/available/healthy status.

The orchestrator must not invent capabilities or claim that a browser, Eitaa, model, notification, or external service has been used when it has not. If no approved AI provider is configured, explain the precise blocker and keep the request queued; do not silently fall back to a paid service. The existing zero-budget, no-Ollama, Firefox native-profile, and no-browser-secret-reading decisions remain in force.

## 8. Acceptance criteria for the next owner-facing release

- [ ] Opening the app lands on a polished light Persian RTL command center.
- [ ] The owner can start a whole-business run without creating or assigning any task.
- [ ] The owner can select only personal-message review, channel operations, content production, or another supported scope and start it.
- [ ] The owner can submit a project brief with optional documents without writing a task breakdown.
- [ ] Internal task decomposition and specialist assignment are generated by the orchestrator.
- [ ] The activity page is read-only for internal tasks and exposes truthful run states.
- [ ] Project delivery supports owner feedback and iterative revisions.
- [ ] Outbound Eitaa actions are exact-payload approval-gated and cannot be triggered by a generic Start action.
- [ ] Unavailable AI/tools are reported honestly; no fake execution or fake completion.
- [ ] Tests cover scope isolation, duplicate-start protection, resumability, approval integrity, attachment integrity, and project revision cycles.

## 9. Implementation sequence

1. Preserve and verify the v0.3.6 baseline and owner-machine constraints.
2. Refine the home screen into the Start-first command center and scope selector.
3. Define the orchestration/run model, domain registry, specialist contract, and persistent run/event states.
4. Use the owner-selected Iran-oriented free web AI provider handoff without API keys or paid providers; model-driven planning remains limited by the manual send/return boundary.
5. Implement read-only source adapters and safe internal operations first.
6. Implement project-agent execution, artifact storage, QA, delivery, and revision loops.
7. Implement inbound Eitaa reading and outbound approval-gated transport only after adapter tests.
8. Add scheduling, recovery, observability, and notification delivery with honest availability guarantees.
9. Run CI, Windows portable build, and owner-machine smoke tests before publishing a new release.

## 10. Historical decisions (superseded where they conflict with the current scope override)

- Windows 10 64-bit desktop application, Python core, Persian RTL, local SQLite.
- Firefox installed on the owner's machine, using the owner's explicitly selected native profile.
- Eitaa Web remains the owner-operated browser surface; EitaaYar is now the separate outbound channel-publication API only.
- Zero budget is mandatory: no paid API, paid model, paid hosting, subscription, billing setup, or paid fallback.
- No Ollama or TinyFish.
- No reading Firefox cookies, passwords, tokens, or private browser storage.
- GitHub is the versioned source of truth for downloadable releases.
- The prompt library is reference material, not the runtime execution engine.


## 11. Historical zero-cost AI and browser notes (superseded where they conflict with the current scope override)

- The owner requires the complete product path to remain free: no paid API, paid model, subscription, billing setup, or automatic paid fallback.
- The selected AI surface is a selectable free web chat service in the persistent Firefox profile; Globot is the default and 1xAi is a limited monthly-credit alternative.
- Vitrin may prepare prompts locally, copy them to the clipboard, and open the visible selected provider. The owner manually submits prompts and imports responses.
- Vitrin must not read browser cookies, passwords, tokens, private storage, or automate/extract provider website output. Therefore this handoff is not unattended execution; do not claim otherwise.
- If the selected provider's free quota is reached, missions remain queued until the owner can continue or choose another free provider. Never switch to a paid route.
