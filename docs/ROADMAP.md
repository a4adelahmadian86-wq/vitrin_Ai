# Roadmap — Vitrin autonomous AI business system

This roadmap is governed by «سند جامع شناخت مسئله و نیاز». Milestones describe validated progress toward the business outcome, not merely completion of local app features. Do not mark a capability complete until its acceptance tests and evidence exist.

## M0 — Re-baseline the product and requirements
- [x] Confirm the problem/needs document as the source of truth.
- [x] Correct the product direction: the bot/system itself must execute the business workflows; ChatGPT manual prompt execution is not the product architecture.
- [ ] Inspect the specialist workflow and extract process stages, roles, dependencies, and quality gates.
- [ ] Translate all problem/needs requirements into a traceable capability map.
- [ ] Reconcile the full specialist workflow document with the native business stages (actual attachment still needs direct retrieval).
- [ ] Define measurable acceptance criteria for content, leads, offers, orders, project delivery, quality, owner control, costs, and reliability.
- [ ] Mark unknowns, conflicts, assumptions, and owner decisions explicitly.
**Exit:** approved requirements baseline and traceability map.

## M1 — Technical and operational feasibility (critical gate)
- [ ] Compare lawful AI execution options that are genuinely usable within the zero-budget constraint.
- [ ] Check model quality for Persian research/content, reasoning, code, file generation, and project delivery.
- [ ] Check quotas, rate limits, privacy/data retention, terms, account eligibility, regional accessibility, uptime, and fallback options.
- [ ] Do not treat ChatGPT website access as an API; do not automate its website or extract session data.
- [ ] Verify Eitaa official integration options, account eligibility, channel/DM permissions, recipient consent, terms, rate limits, and actual send/receive behavior.
- [ ] Evaluate hosting, durable storage, scheduling, backups, owner notifications, and costs.
- [ ] Record which requirements are feasible, conditionally feasible, or infeasible with evidence.
**Exit:** feasibility report and architecture decision record. If no compliant AI runtime is available, stop architecture commitments and present realistic choices.

## M2 — Core system foundation
- [ ] Select architecture only from M1 evidence.
- [ ] Implement durable task/state storage, audit events, secrets handling, configuration, and recovery.
- [ ] Implement orchestration, capability/tool registry, permission checks, and safe task execution.
- [ ] Implement owner dashboard and persistent approval queue.
- [ ] Implement tests for restart, recovery, permissions, data isolation, and failure behavior.
**Exit:** reliable internal runtime in simulation, with no unauthorized external actions.

## M3 — Business intelligence and planning
- [ ] Market and competitor research with dated sources and evidence records.
- [ ] Customer segments, needs, demand validation, and opportunity ranking.
- [ ] Business model, initial offer candidates, and measurable assumptions.
- [ ] Owner-facing decision briefs only where a genuine owner decision is required.
**Exit:** evidence-based initial business plan and candidate offers, with no unsupported market claims.

## M4 — Brand and content operations
- [ ] Finalize brand positioning, voice, visual identity, and character based on source materials and owner decisions.
- [ ] Build research-to-content workflow with source verification and IP checks.
- [ ] Create content calendar, drafts, media, and quality checks.
- [ ] Prepare publication queue with exact previews and owner approval before every publication.
**Exit:** tested content pipeline; publishing remains disabled until the Eitaa gate is passed.

## M5 — Audience, leads, offers, and orders
- [ ] Implement permitted inbound capture and customer-need extraction.
- [ ] Implement lead classification and follow-up drafting.
- [ ] Build approved service/product catalog with demonstrated capability evidence.
- [ ] Assess each order for feasibility, scope, risk, and capacity.
- [ ] Prepare proposals and customer messages; require owner approval before external transmission or commitments.
**Exit:** end-to-end simulated lead-to-approved-order workflow.

## M6 — Project execution and delivery
- [ ] Implement project planning and task decomposition.
- [ ] Connect only approved tools that pass security and feasibility review.
- [ ] Generate artifacts, maintain versions, and run deterministic tests.
- [ ] Add independent or cross-check QA where feasible.
- [ ] Escalate work that cannot be reliably executed or independently evaluated.
- [ ] Prepare delivery package and exact customer communication for approval.
**Exit:** tested delivery workflow for a narrow set of explicitly validated services.

## M7 — Controlled channel pilot
- [ ] Complete Eitaa legal, technical, account, permission, and privacy review.
- [ ] Run narrowly scoped owner-approved inbound/outbound tests only if officially supported.
- [ ] Measure actual delivery, notification latency, failures, quotas, and operating cost.
- [ ] Keep exact-payload approval as a hard gate.
**Exit:** owner reviews evidence and explicitly authorizes any limited live operation.

## M8 — Measurement, optimization, and expansion
- [ ] Track audience quality, leads, conversion, revenue, cost, delivery quality, and owner effort.
- [ ] Improve workflows based on evidence and customer feedback.
- [ ] Add services/products only after capability tests and owner approval.
- [ ] Evaluate website expansion and eventual Farast integration without mixing current product boundaries.
**Exit:** stable, measurable business operations and a justified expansion plan.

## Current status

The repository is an early Python scaffold with policy tests. It is not yet connected to an AI runtime or Eitaa and does not currently perform the business workflows. Previous policy tests passing do not validate these capabilities.
