# Requirements traceability — Vitrin

## Current owner-approved scope override — v0.3.66

The table and business requirements below preserve the original, broader whole-business brief for historical traceability. They do not define the active product scope. The current Vitrin product is limited to creating, managing and publishing content for the owner's Eitaa channel.

**Included in the active product:**
- Public market/topic research and public channel-context analysis.
- One-click channel cycle: bounded public snapshot, observed-view analytics, lexical content-pillar coverage, public research, topic prioritization and a validated structured draft handoff.
- Strict draft import: exactly one structured marker pair is required; ambiguous/multiple blocks and incomplete marker pairs are rejected.
- Independent topic selection, editorial planning and internal task decomposition.
- Persian channel-content drafting, revision, QA checklist, local media/file preparation and content-library management.
- Channel calendar and publication queue.
- Eitaa Web through the owner's dedicated Firefox profile for manual login and limited public-page diagnostics.
- EitaaYar as a separate outbound channel-publication API only. The current adapter uses `getMe`, `sendMessage` and `sendFile` for media. The [official API PDF](https://eitaayar.ir/assets/download/API_eitaayar.ir.pdf) lists `sendDocument` in its method index (PDF p. 2), while the detailed upload section names `sendFile` and the `file` field (PDF p. 4); the general request section permits multipart form data (PDF p. 1). The documentation mismatch remains unresolved until a live, owner-approved upload test. No alternate-method fallback or automatic retry is permitted. EitaaYar is not used for private messages or inbox access.
- Optional Groq Free API execution behind explicit privacy/cost consent. ChatGPT Web remains a visible, owner-mediated handoff; Vitrin does not automate submission or scrape/extract its output.
- Internal research, topic selection, drafting, QA and file preparation do not require approval. Only the exact outbound channel payload requires explicit owner approval.

**Excluded from active UI and execution:** customer/lead/order management, customer project execution, private inbox reading, private-message classification/replies and direct messaging. Existing legacy tables, adapters and historical workflow documents are retained for compatibility/traceability but do not authorize those features to be exposed or run.

**Current published preview:** v0.3.66. The verified EXE and acceptance state are maintained in `docs/ROADMAP.md`. CI/build results are not proof of live EitaaYar admin permission or public post delivery.

The R06–R10 customer/order/project requirements and any broader business-operator rows below are historical source requirements, not active v0.3.66 acceptance requirements.

**Source of truth:** «سند جامع مسئله و نیاز» (project reference document in Notion)  
**Market:** Iran  
**Current channel:** Eitaa  
**Status:** historical traceability of the original broader brief. W02 contains 63 evidence records (50 buyer-side project records, five seller service pages, one seller category snapshot and seven context records). A direct-source audit corrected several misattributed/duplicate project records and the CSV now has 63 unique IDs and URL strings; complete direct-page verification, field validation, payment outcomes and customer interviews remain open. These market-evidence records do not expand the active product beyond channel content.

This document maps business outcomes to native system capabilities and verification. It does not treat the execution prompt library as a runtime engine. The S01–S15 identifiers refer to the W01 business-stage baseline.

| Requirement | Business need from source | Native capability required | Stage coverage | Acceptance evidence |
|---|---|---|---|---|
| R01 | Research market and opportunities | Dated source collection, claim extraction, competitor/customer evidence, confidence and limitations | S02–S05, S15 | Reproducible evidence register; source URL and observation date; independent verification |
| R02 | Build a trusted AI brand | Positioning, voice, identity, brand character and consistency checks | S08 | Versioned brand guide and reviewed sample assets |
| R03 | Produce useful, current content | Editorial planning, research, drafting, fact/IP checks, QA and versioning | S09 | Each draft has sources, QA result and clear status |
| R04 | Attract real relevant audiences | Channel/content experiments, audience metrics, ethical growth and anti-spam controls | S10, S15 | Dated metrics; no fabricated reach or engagement |
| R05 | Identify sellable services/products | Opportunity screening, demand evidence, capability fit, cost and scope | S02–S07 | Candidate service/product record; no offer marked approved without evidence and owner authorization |
| R06 | Receive and understand customer requests | Permitted inbound capture, need extraction, clarification and lead classification | S10–S11 | Traceable lead record; data minimization and consent basis |
| R07 | Qualify orders and avoid overpromising | Scope/capability/capacity/risk assessment and escalation | S07, S11 | Explicit pass/decline/clarification decision with evidence |
| R08 | Prepare price and commitments | Cost calculation, assumptions, scope, delivery estimate and proposal draft | S12 | Versioned proposal; no customer commitment before exact approval |
| R09 | Execute projects with AI | Task decomposition, tool registry, artifact versioning, retries and audit | S13 | Deliverable and reproducible execution log for a tested service |
| R10 | Professional quality and delivery | Deterministic checks, independent review where feasible, defect return loop | S07, S14 | Acceptance checklist and QA report; critical defects block delivery |
| R11 | Owner controls outbound Eitaa messages | Persistent approval queue for each exact Eitaa message payload, destination and attachment hashes; reject/edit/approve; pending survives restart | Message-producing tasks in W-02/W-04/W-09/W-10/W-11/W-12/W-13/W-14 | No Eitaa send without exact approval; internal work continues while approval is pending |
| R12 | Minimize owner's daily operational work | Native orchestration, task queue, clear dashboard and only genuine owner escalations | All | Simulated end-to-end run; measure owner actions/time |
| R13 | Operate reliably and recover from errors | Durable state, audit events, retries, backup/restore, health checks and safe-stop behavior | All | Restart/recovery and failure-injection tests |
| R14 | Zero budget and cost transparency | Cost guard, free quota visibility, no paid fallback, explicit authorization before any charge | All | Test that exhausted free quota blocks paid requests and sends |
| R15 | Preserve privacy and IP | Local storage, data minimization, secrets outside Git, source/license checks, no unauthorized customer portfolio use | All | Security review; secret scan; data-handling evidence |
| R16 | Keep Vitrin separate from Farast | Separate catalogs, data boundaries and product eligibility rules | S01, S05, S06, S15 | Tests proving Farast-only file products are not inserted into Vitrin catalog by default |
| R17 | Measure business performance | Audience, leads, conversion, revenue, cost, delivery quality and owner effort | S15 | KPI definitions and reproducible reports |
| R18 | Enable future expansion | Replaceable adapters, versioned workflow definitions and stable data model | S01, S15 | Compatibility and migration tests |
| R19 | Validate AI capability before selling | Normal, incomplete and edge-case tests; explicit known limitations | S06–S07 | Capability report with pass/fail evidence; no claim based on prompt alone |
| R20 | No false claims or fabricated proof | Provenance labels, source citations, hypothetical/demo labels, claims QA | S02, S07, S09, S14 | Automated/manual checklist; no fake customers, results, revenue or portfolio |

## Explicit constraints and conflicts

1. The original business brief prefers persistent/24-hour operation and low dependence on the owner's PC. The later explicit architecture decision selects a local Windows/Python/Firefox runtime. These cannot both be guaranteed: local work and browser sessions stop when the PC is off or asleep. The first release must state this limitation and may use Windows startup/keep-awake guidance only with owner consent. A future always-on host requires a separate decision and likely a cost/privacy trade-off.
2. The original brief wants broad AI autonomy but also zero budget and no external specialist. In the active product, ChatGPT Web is a visible owner-mediated handoff and is not automated or scraped. Groq is an optional Free-tier API path behind explicit authorization, no-billing, ZDR and U.S.-processing confirmations; it has quotas and is not a guarantee of unattended dynamic-agent execution. Ollama remains excluded for the owner's hardware.
3. Free model APIs may use submitted content to improve provider services and have quotas/availability constraints. Customer personal data and confidential information must not be sent to such a provider without explicit owner authorization and an approved data-handling plan.
4. EitaaYar is the selected outbound channel-publication adapter, separate from the owner's Eitaa Web/Firefox session. The current client sends media through `sendFile` with the `file` upload field, matching the detailed upload section on PDF page 4; the same official PDF lists `sendDocument` in its method index on page 2. The general request section permits multipart form data (page 1). This internal documentation mismatch remains unresolved until a live, owner-approved upload test; no automatic fallback to `sendDocument` is attempted. No-send token/channel verification is required before scheduling, every outbound post still requires exact owner approval, and no alternate-method fallback is attempted. Live bot admin permission and public post delivery remain unverified. Private inbox and direct messaging remain excluded.
5. The approved final specialist workflow is now mirrored at `docs/reference/سند-ورک‌فلوی-متخصص-و-نقشه-اجرای-هوشمند.md` and mapped to the native registry in `docs/reference/WORKFLOW_STAGE_CROSSWALK.md`. The separate architect prompt is a template, not the final workflow.

## Current implementation evidence

- v0.3.66 structured-draft importer: exactly one marker pair is accepted; duplicate/multiple blocks are rejected with regression tests. One-click content cycle: bounded public-channel snapshot, explicit unknown-view handling, lexical topic-pillar analysis, bounded research context, structured selected-topic JSON contract, and source-URL membership checks before content-library import. ChatGPT Web remains manual; no post is published by this cycle.

- Desktop shell, task/approval persistence and local database: committed. Generic tasks now support audited queued/active/blocked/done/cancelled transitions; completion, blocking, cancellation and reopening require a result/reason, with migration tests for existing databases.
- Local business operations repository: market evidence, customer segments, candidate offers, capability scenarios, leads, order qualification, proposal drafts, customer-acceptance evidence, projects/tasks, QA reports, content drafts and KPI snapshots; writes are validated and audited.
- Capability readiness requires passing normal, incomplete and edge scenarios; sensitive offers additionally require independent review. A service remains a candidate until the owner explicitly selects its target segment and activates the tested offer. Orders cannot be qualified unless the linked offer has passed capability tests and is owner-activated. Projects require recorded customer-acceptance evidence; QA is blocked until every project task is done with an output reference.
- Desktop operations UI supports manual market evidence, segments, capability tests, owner-controlled offer activation, leads, orders, assessments, proposal drafts, customer-acceptance evidence, projects/tasks, output references, manual QA and KPI snapshots. The W02 v0.3 CSV is bundled and its 63 evidence IDs are imported idempotently into the local evidence store on first startup; the legacy operations tab can re-sync it. That historical operations surface is not part of the active channel-content workflow and does not send or publish messages.
- Verified manual, normal-exit and scheduled-while-open SQLite backup snapshots with 20-copy retention: committed; guided restore flow implemented and tested. Startup integrity checking and owner-confirmed restore from a validated snapshot are implemented; the corrupt database and WAL/SHM sidecars are preserved and a recovery audit event is recorded.
- In-app pending approval popup with exact destination/text/attachment hashes and reject/edit/approve controls: committed; external alert while app is closed remains unavailable.
- Native 15-stage registry, prerequisite checks, evidence-required completion and stage audit events: committed. Stage rows expose W/A identifiers, specialist acceptance criteria, decision and owner gates; selected-stage details appear in the desktop UI. Versioned reopening resets dependent stages and preserves prior evidence in the audit history.
- Attachment byte hashing and payload re-verification: committed.
- Groq Free Plan client with fixed endpoint/model allowlist, fail-closed rate-limit handling, explicit owner-consent gates, Windows DPAPI secret storage and local setup UI: committed; no API key or provider account is connected.
- Latest verified source/release: Preview v0.3.66. Linux CI (run 47329222568): 251 passed, 3 skipped; Windows build (run 47329222953): 253 passed, 1 skipped. The packaged Windows executable passed its 15-second startup smoke test. Exact EXE size, SHA-256 and release commit are recorded in `docs/ROADMAP.md`.
- EitaaYar no-send verification is bound to the exact token fingerprint and persistent settings revision; stale background results are ignored, legacy channel-only verification is not trusted after upgrade, and immediate/scheduled dispatch all enforce the token-bound check.
- Dedicated Firefox profile registration and visible-site launcher: committed; actual Windows profile launch still requires owner-machine test.
- The workflow registry now exposes W/A/S identifiers, specialist acceptance criteria, decision gates and owner gates; regression coverage verifies all 15 mappings and the nonlinear dependencies.
- Windows portable build: latest build and packaged-executable startup smoke test succeeded (run 44939459562).
- Not implemented or not accepted on the owner's machine: unattended ChatGPT Web operation, dynamic autonomous-agent discovery, live authenticated Firefox owner-session behavior, EitaaYar bot admin permission and real public post visibility, notifications while the local app is closed, independent automated factual QA, and 24/7 runtime. Customer/order/project workflows and private messaging are outside active scope even where legacy data structures remain.
