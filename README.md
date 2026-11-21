# Vitrin AI — autonomous AI business operations system

## Mission and source of truth

The product is intended to build and operate the Vitrin business described in **«سند جامع شناخت مسئله و نیاز»**. That document is the business source of truth and the acceptance baseline. The goal is not merely a content scheduler, chatbot, or local file organizer: it is an integrated AI-enabled business system that can research the market, build the brand, create and quality-check content, attract and qualify leads, present approved services/products, receive and assess orders, execute feasible projects, prepare deliverables, and track performance — with minimal routine owner involvement.

The business starts in Iran through the existing Vitrin Eitaa channel, remains independent from Farast for now, and may connect to Farast in the future. The current budget is zero. No capability, revenue, uptime, or integration may be claimed before it is tested.

## Important correction to the previous direction

The execution prompt library (A-01..A-15 and AUX prompts) is **not** the runtime engine and is no longer the basis for implementing the bot. Do not embed it as a prompt registry or ask the owner to manually execute it as the product workflow. The bot's own capabilities and workflows must be derived from the problem/needs document and validated feasibility work.

The specialist workflow may be used as a process and quality reference after it is inspected. It does not override the business source of truth or dictate a specific technical architecture.

## Final owner experience: one Vitrin interface

The finished product must be operated through the Vitrin application's own Persian RTL interface only. Routine use must not require CMD, PowerShell, Python commands, GitHub, Notion, database consoles, provider dashboards, or manual file management.

The preferred owner experience is an installable Progressive Web App (PWA), accessible from a normal browser and installable as an app-like window. It will contain the dashboard, conversational assistant, tasks/projects, content, leads/customers, orders/services, products, approvals, reports, and guided settings/connections. Technical services remain behind the interface. See docs/OWNER_UI_SPEC.md.

## Provisional cloud direction

Initial feasibility research makes Cloudflare Pages/Workers + D1 + Workers AI the leading zero-budget candidate for a cloud-hosted PWA and backend. This is not yet approved for production: account eligibility, Persian model quality, privacy, free quotas, scheduled reliability, backup/restore, and deployment must pass tests. See docs/ADR-001-CLOUD-AND-UI.md. Free quotas are not an uptime guarantee.

## Native business workflow

The bot's own workflow is defined in docs/BUSINESS_WORKFLOW.md using 15 business stages derived from the project baseline. These are native workflow states, not prompt templates; the bot orchestrates them internally and tracks gates, dependencies and evidence. The old prompt library is not part of runtime execution.

## Product direction

The intended system is an autonomous coordinator with replaceable AI and service adapters. Its eventual functional areas include:

- business planning, prioritization, and continuous market/opportunity research;
- brand, editorial planning, content production, fact-checking, and publication preparation;
- audience and lead capture, classification, follow-up preparation, and customer communication;
- service/product catalog and capability evidence;
- order intake, scope assessment, feasibility/risk checks, and proposal preparation;
- project execution using approved tools, artifact production, deterministic checks, and quality assurance;
- owner approval and safe outbound-message delivery;
- metrics, cost tracking, audit history, failure recovery, and continuous improvement.

These are target capabilities, not claims that they are already implemented. Each capability must have explicit inputs, outputs, permissions, quality gates, tests, and a fallback behavior.

## Owner control and safety

The owner remains the final decision-maker for sensitive business commitments. At minimum, no real outbound message may be sent or published without the owner's explicit approval of the exact destination, message, and attachments immediately before transmission. Silence, delay, or closing a popup is never approval. Approval is single-use and bound to the exact approved payload; any change requires a new approval. Pending requests must persist.

The project must preserve the zero-budget constraint: no paid API, hosting, domain, or other cost may be incurred without the owner's prior decision. Do not assume that free services provide durable uptime or production-grade capacity. Do not accept or advertise a service until the system has demonstrated it can deliver it reliably and assess its output.

## Technical feasibility is an early gate

The AI runtime/provider is not yet selected. The project has previously ruled out paid APIs and local LLM/Ollama because of budget and hardware constraints. The ChatGPT website must not be automated or scraped, and its cookies, browser storage, or session data must not be accessed. A ChatGPT subscription through the website is not automatically an API entitlement.

Therefore, the first engineering task is to compare lawful, accessible, zero-cost or explicitly owner-approved AI execution options and the integrations needed for the business. If no viable free option meets minimum quality, privacy, reliability, and availability requirements, record the gap and present realistic trade-offs rather than pretending the bot can operate autonomously.

Eitaa integration is also unverified. Official documentation does not prove that this owner's account, channel, or target actions are eligible. Any adapter remains disabled until permissions, terms, delivery, notification behavior, cost, and reliability are tested.

## Current implementation status

The repository is an early Python scaffold with policy tests. It is not yet an autonomous business system and is not currently connected to an AI runtime, Eitaa, customer inbox, payment system, or production hosting. Existing passing tests validate only the tested policy behavior; they do not validate business capabilities.

## Development principles

- Derive requirements from the problem/needs document; distinguish requirements from design decisions.
- Validate feasibility before committing to an architecture or dependency.
- Prefer free, secure, replaceable components; document unavoidable trade-offs.
- Keep credentials, tokens, customer data, and private runtime state outside Git.
- Use deterministic code for permissions, approvals, state transitions, checksums, and repeatable QA.
- Use AI for research, reasoning, content, and tasks that require language or judgment, with evidence and confidence tracking.
- Stop and escalate when capability, legality, permission, or quality is uncertain.
- Preserve Vitrin/Farast separation unless the owner explicitly changes it.

## Windows setup

Python 3.14.10 is compatible with the current Python >=3.11 project requirement. Follow [Windows setup](docs/LOCAL_SETUP_WINDOWS.md).
