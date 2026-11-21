# ADR-001 — Owner interface and zero-budget cloud direction

- Status: **SUPERSEDED — historical proposal only**
- Date: 2026-11-21
- Decision owner: Project engineering lead; owner retains business and cost authority.

## Superseding owner decision (2026-11-21)

The owner later explicitly reaffirmed the already-agreed local architecture: Windows 10, local Python coordinator, a Persian desktop UI, and the installed Firefox using one persistent profile named Vitrin-AI for both Eitaa Web and ChatGPT Web. The owner rejected a parallel Cloudflare/PWA product. Therefore none of the Cloudflare/PWA choices below is an active implementation instruction. This ADR is retained only as decision history and evidence about previously considered cloud options. The current architecture is documented in `docs/ARCHITECTURE.md`.

## Context

The source of truth is «سند جامع شناخت مسئله و نیاز». The owner has no technical implementation role and has explicitly required that, in the finished product, all routine interaction happen through the Vitrin application's own user interface — not CMD, PowerShell, Python, GitHub, Notion, provider dashboards, or file management.

The source document prefers zero cost, persistent operations, low dependency on the owner's PC, high AI usage, Persian content, Eitaa as the initial channel, and human control over sensitive external actions. These requirements conflict with the reliability limits of many free hosting and AI services. The system must not conceal that conflict.

## Decision

1. Build one Persian-first, RTL Progressive Web App as the only owner-facing operating interface.
2. Prefer a cloud-hosted, serverless backend so scheduled internal work does not depend on the owner's PC being on.
3. Use Cloudflare Pages/Workers + D1 as the first deployment candidate, with Workers AI as the first model candidate.
4. Keep the AI runtime behind a provider adapter. OpenRouter free models may be evaluated as an optional fallback, not a production guarantee.
5. Keep Eitaa transport behind a disabled adapter until permissions, supported actions, privacy, delivery, and owner approval flow are tested.
6. Do not incur charges or activate paid tiers. Set account spending controls to zero where supported and fail closed when a free quota is exhausted.
7. Build a guided setup and connection experience into Vitrin itself. Routine owner operation must not require third-party technical dashboards.
8. Keep the owner approval gate for exact outbound content/destination/attachments. Internal work continues without routine approval.

## Evidence and constraints

### Cloudflare candidate

Current Cloudflare documentation describes:
- Workers Free: 100,000 requests/day and 10 ms CPU time per invocation, with other platform limits.
- Workers AI: 10,000 Neurons/day included at no charge on Workers Free; exceeding the free allocation is not allowed on Workers Free.
- Cron Triggers for scheduled background work.
- D1 free limits: 5 million rows read/day, 100,000 rows written/day, 5 GB total storage across free plan; queries fail after daily limits are reached.

This is enough to prototype a lightweight orchestration/UI backend, not evidence of production-grade 24/7 reliability or sufficient Persian model quality. AI inference quota is not a token quota and varies by model.

Official sources:
- https://developers.cloudflare.com/workers/platform/limits/
- https://developers.cloudflare.com/workers-ai/platform/pricing/
- https://developers.cloudflare.com/workers/configuration/cron-triggers/
- https://developers.cloudflare.com/d1/platform/pricing/

### Rejected as primary always-on backend

Floot was also evaluated as a chat-driven full-stack app builder. Its Free plan provides a one-time $3 hosting credit and no recurring hosting allowance; scheduled jobs run only on paid plans. It may be useful for a disposable preview, but it does not satisfy the zero-budget autonomous runtime requirement and is not selected as the production host. Sources: https://floot.com/pricing and https://floot.com/docs/platform/reliability-and-limits.



Render Free web services spin down after 15 minutes without inbound traffic, have ephemeral local filesystems, and may restart. Supabase Free projects can pause after a week of low activity. These are not suitable as the primary durable scheduler/runtime without workarounds or paid upgrades.

Sources:
- https://render.com/docs/free
- https://supabase.com/kb/faqs/platform/free-project-pausing

### AI provider candidates

- Workers AI is the preferred first candidate because it is integrated with the proposed hosting and has a stated free daily allowance. Model choice must be benchmarked for Persian language, reasoning, structured output, and tool-use reliability.
- OpenRouter lists free models and a free request allowance, but the allowance is limited (currently 50 requests/day for free variants without purchased credits) and providers/models can change. It is a contingency/test option, not a reliability guarantee.
- Gemini Developer API also lists free-tier models, but its free-tier data use and regional/account eligibility must be reviewed before any customer data is sent.

Sources:
- https://developers.cloudflare.com/workers-ai/platform/pricing/
- https://openrouter.ai/collections/free-models/
- https://ai.google.dev/gemini-api/docs/pricing

### Web research adapter

Tavily is the leading first search-adapter candidate: its Researcher Free plan currently provides 1,000 API credits/month without a credit card, and its policy permits use in customer-facing commercial apps. Free access is as-is without support or warranties, so it is suitable for a constrained research pilot, not a reliability guarantee. Use only public business queries until its data-handling terms are reviewed. The key must never be placed in Git or browser code; secure connection through the Vitrin settings requires encrypted server-side secret storage.

Sources:
- https://www.tavily.com/pricing
- https://help.tavily.com/articles/5880393096-permitted-use-customer-applications

### Eitaa

The Eitaa documentation repository describes an EitaaYar API endpoint for sending messages and states that sending to an individual requires the user to grant permission by starting the bot or opening a direct link. It also describes an initial free message credit balance. This is evidence of a documented integration path, not proof of the owner's account eligibility, channel posting permissions, inbound event coverage, or suitability for production.

Source:
- https://github.com/eitaa/Documentation/blob/main/docs/Develop/SendMassage.md

## Architecture outline

- Frontend: static PWA, Persian RTL, hosted at edge.
- Backend: Workers API with authenticated owner sessions.
- Persistence: D1 for structured business state; R2 only if artifact storage is needed and free quota/retention is acceptable.
- AI: Workers AI adapter first; provider fallback adapter only after privacy/quality/quotas reviewed.
- Scheduling: Cron Trigger + durable task state; no reliance on a browser tab staying open.
- External channels: Eitaa adapter disabled by default; exact-payload approval enforced in backend.
- Secrets: Cloudflare encrypted secrets, never committed to Git or placed in browser code.
- Observability: minimal protected logs, audit events, health status, quota and cost guards.
- Owner interaction: PWA only after deployment.

## Mandatory feasibility tests before production

1. Verify Cloudflare account creation, Pages/Workers/D1/AI access, and free-tier eligibility for the owner.
2. Benchmark available Workers AI models on Persian research, content, reasoning, classification, structured extraction and code generation.
3. Verify model data handling and privacy terms; never send sensitive customer data to a model until approved.
4. Test scheduled triggers over multiple days and observe missed runs, cold starts, retries and quota exhaustion.
5. Verify D1 durability, backup/export, restore and data retention.
6. Verify EitaaYar account registration, token lifecycle, channel posting, inbound updates, private-message permission, media upload, delivery confirmation and rate limits.
7. Test the approval gate against altered destinations, edited messages, changed attachments, retries, duplicate requests and restarts.
8. Test that the owner can perform every routine task entirely through the Vitrin UI.
9. Test failure mode: when free quota or provider access is exhausted, internal safe tasks queue and external sends remain blocked; no automatic paid fallback.

## Consequences and known trade-offs

- Cloudflare recommends that production Workers use a route or custom domain rather than workers.dev; workers.dev is described as intended for personal/hobby projects, not business-critical workloads. Therefore workers.dev is acceptable for a protected pilot and validation, not a permanent production reliability promise. A business-critical domain/hosting decision may eventually require a cost or an alternative approved by the owner. Source: https://developers.cloudflare.com/workers/configuration/routing/workers-dev/

- A genuinely always-on, professionally reliable service may not be achievable indefinitely at zero cost. Cloudflare's free quotas and service terms can change.
- Workers AI quality may not meet the business's standards for every task; fallback models may be rate-limited or unavailable.
- The owner may need a one-time guided account authorization or API-key action for external providers. The application should make this a guided UI flow, not a technical task.
- A fully no-touch deployment cannot be guaranteed without access to the owner's cloud account and explicit authorization. Deployment credentials must never be requested in chat or committed to Git.
- The product should remain useful when AI or Eitaa is unavailable: tasks, drafts, approvals, artifacts, logs and retry queues remain visible in the same UI.
