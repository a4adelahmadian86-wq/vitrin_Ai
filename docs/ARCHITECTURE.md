# Product and technical architecture — discovery baseline

## 1. Product mission

Build an AI-enabled operating system that can help create and run the Vitrin business defined in «سند جامع شناخت مسئله و نیاز». The local repository is not the product boundary: the intended product includes the business workflows, AI capabilities, integrations, safety controls, and operational infrastructure required to reach that outcome.

The problem/needs document is the source of truth. This architecture is provisional and must be revised when feasibility evidence or owner decisions require it.

## 2. Explicitly rejected assumption

The previous design treated ChatGPT as the substantive executor and the local app as a passive support tool. That is no longer the target.

The execution prompt library A-01..A-15/AUX is not to be embedded as the bot's runtime workflow engine and is not a required manual execution sequence. It is excluded from the implementation baseline unless a specific part is independently found useful. The specialist workflow may inform process design and quality gates, but does not dictate the technical implementation.

## 3. Target business capabilities

These capabilities are derived from the business outcomes in the problem/needs document. They are logical capability areas, not yet a finalized component topology.

1. **Business intelligence and planning** — market/competitor research, opportunity discovery, evidence capture, prioritization, and goal tracking.
2. **Brand and content operations** — brand identity, editorial planning, research, content creation, fact-checking, media preparation, quality review, and publication queue.
3. **Audience and lead operations** — permitted inbound-channel monitoring, lead capture, classification, customer-need discovery, and follow-up preparation.
4. **Offer and catalog management** — service/product candidates, capability evidence, approved catalog, scope boundaries, and versioned descriptions.
5. **Order and proposal management** — request intake, requirements extraction, feasibility/risk assessment, estimate/proposal preparation, and approval gates for commitments.
6. **Project delivery** — task decomposition, tool selection, execution, artifact/version management, testing, independent QA where possible, and delivery preparation.
7. **Customer communications** — response drafting, status tracking, exact-message approval, and permitted outbound transport.
8. **Business analytics** — audience, lead, conversion, revenue/cost, delivery quality, and system-health metrics.
9. **Reliability and governance** — persistent state, audit trail, permission boundaries, retry policy, failure handling, backups, and recovery.

## 4. Runtime architecture — decisions intentionally open

Do not choose a specific model provider, cloud host, database topology, queue, browser automation framework, or Eitaa method until feasibility research is complete.

The eventual system is expected to need:
- an orchestration layer that coordinates goals, tasks, state, and tool calls;
- one or more AI execution adapters, replaceable without rewriting business logic;
- deterministic policy and workflow services for permissions, approvals, state transitions, and validation;
- tool/integration adapters for research, files, content/media, Eitaa, and any later approved channels;
- durable storage for tasks, artifacts, evidence, leads, orders, approvals, and audit events;
- a simple owner dashboard and persistent approval interface;
- monitoring, backups, and recovery.

The AI runtime is the critical unresolved dependency. The owner has a zero-budget constraint, no local LLM/Ollama due to hardware limits, and must not have the ChatGPT website automated, scraped, or its session data accessed. A ChatGPT web subscription is not an API. Investigate legitimate free-tier or owner-approved alternatives, their quotas, terms, privacy, model quality, regional accessibility, and uptime. If none is adequate, surface the gap and options before implementation.

## 5. Human control and outbound actions

Internal research, planning, drafting, file creation, QA, and routine task prioritization should proceed autonomously within approved constraints.

Before any actual external message or publication, the system must:
- show the exact destination;
- show the complete exact text and every attachment;
- identify the action and its risk;
- obtain explicit Approve / Reject / Edit from the owner;
- bind approval to exact destination, content, and attachment hashes;
- treat approval as single-use;
- invalidate approval after any change;
- persist pending requests until a response arrives.

No response, timeout, popup closure, or restart is approval. No outbound action may occur without a valid approval record. No payments, transfers, or other irreversible financial actions are included in the initial scope.

## 6. Eitaa integration boundary

Eitaa is the initial business channel, but the integration is not proven. Official documentation, account eligibility, developer access, channel/DM permissions, recipient consent, terms, rate limits, delivery, device notifications, cost, and reliability must be checked separately. No workaround for missing permissions is allowed. Keep sending disabled until a narrow, explicitly approved pilot has passed.

## 7. Security and data boundaries

- Never collect or expose ChatGPT cookies, tokens, browser storage, or session data.
- Never store credentials or API keys in Git, Notion, or chat.
- Keep secrets in an appropriate local secret store/environment mechanism after design review.
- Minimize customer personal data; redact identifiers from routine logs.
- Use dedicated, least-privilege integration identities where supported.
- Do not use customer material in public examples without permission.
- Respect intellectual-property and platform terms.
- Keep Vitrin separate from Farast products and data unless explicitly authorized.

## 8. Reliability and quality

Every externally visible capability needs acceptance criteria and reproducible tests. AI-generated claims require evidence and confidence; important factual claims need source verification. Project delivery needs capability checks before acceptance, deterministic tests where possible, and clear escalation when independent evaluation is unavailable.

Unknown permission, uncertain destination, unexpected UI/API behavior, changed payload, failed validation, or unresolved critical quality issue must block the affected external action. Noncritical failures should be isolated and logged so unrelated safe work can continue.

## 9. Implementation status

The repository currently contains an early Python scaffold and policy tests only. It is not an autonomous business system. No live AI provider, Eitaa adapter, customer inbox, scheduler, or production hosting is active.

## 10. Next architecture gate

Complete requirements decomposition and technical feasibility before selecting the implementation topology:
1. map every business outcome to capabilities and measurable acceptance criteria;
2. inspect the specialist workflow and extract process/quality gates;
3. compare AI runtime options under the zero-budget, privacy, access, and quality constraints;
4. verify Eitaa and other necessary integrations;
5. assess hosting, persistence, notification, backup, and uptime options;
6. produce an evidence-based architecture decision record with unresolved blockers and owner decisions.
