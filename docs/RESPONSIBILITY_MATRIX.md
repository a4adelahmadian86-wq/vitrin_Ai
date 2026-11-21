# Responsibility matrix — Vitrin autonomous AI business system

**Mission:** achieve the business outcomes in «سند جامع شناخت مسئله و نیاز». The system should perform internal business operations autonomously within verified capabilities and owner-approved constraints. The owner should not need to manage technical implementation or routine internal work.

## 1. System responsibilities

| Capability | Primary responsibility | Required behavior |
|---|---|---|
| Goal and task orchestration | Vitrin system | Decompose the business objective, prioritize work, maintain dependencies, and continue safe internal tasks |
| Market intelligence | AI research services + deterministic evidence store | Research customers, competitors, demand, and opportunities; retain dated sources and confidence |
| Brand and content | AI content services + content QA | Plan, draft, fact-check, prepare media, and maintain consistent brand voice |
| Audience and lead operations | Approved channel adapters + AI classification | Capture only permitted inbound information, classify leads, and prepare follow-ups |
| Offer/catalog management | AI analysis + capability registry | Propose new offers; publish only owner-approved offers backed by demonstrated capability |
| Order assessment | AI analysis + rules | Extract requirements, assess fit, scope, risks, and feasibility before commitments |
| Project execution | AI agent/tool runtime + deterministic tools | Execute only validated tasks, preserve artifacts, test outputs, and report blockers |
| Quality assurance | Deterministic tests + independent AI review where appropriate | Check acceptance criteria, evidence, correctness, and reproducibility |
| Customer communication | AI drafting + approval gate + permitted transport | Prepare exact messages; transmit only after owner approval |
| Analytics and optimization | System analytics | Track audience, leads, conversion, revenue, costs, delivery quality, and owner effort |
| Persistence and recovery | Local/cloud infrastructure selected after feasibility | Preserve tasks, artifacts, approvals, and audit history across restart/failure |

## 2. Owner responsibilities

The owner:
- sets business boundaries and final priorities when a genuine strategic choice is required;
- approves or rejects exact outbound messages immediately before transmission;
- decides whether to incur any cost (the default budget is zero);
- approves adding new services/products to the public catalog;
- reviews exceptional risks, unresolved quality issues, and irreversible commitments.

The owner is not expected to choose frameworks, model providers, databases, hosting, or implementation details. The project lead/assistant makes those technical decisions based on evidence and reports material trade-offs.

## 3. Approval policy

No external message or publication may be sent without explicit owner approval of the exact destination, message, and attachments immediately before transmission.

This covers channel posts, direct messages, replies, project acceptance/rejection, prices/proposals, schedules, progress updates, and delivery messages.

- Preview must show destination, complete text, and exact attachments.
- Choices: Approve / Reject / Edit.
- Silence, popup closure, delay, or restart never counts as approval.
- Pending approvals persist until the owner responds.
- Approval is single-use and bound to the exact payload and destination; any change requires a new approval.
- Internal research, planning, drafting, file creation, QA, and routine prioritization do not require owner approval.
- No payment, transfer, or irreversible financial action is authorized in the initial scope.

## 4. AI runtime and integration boundaries

The AI execution runtime is a design decision still subject to feasibility. The system must not assume a paid API, local LLM, or ChatGPT website automation. Never scrape ChatGPT web sessions or access cookies, tokens, or private browser storage.

Only integrations with documented permissions, acceptable privacy, and verified behavior may be enabled. Eitaa is the initial target channel, but receiving/sending permissions and actual operational feasibility must be verified for the owner's account before activation.

## 5. Technical ownership

The project lead selects and validates:
- orchestration and agent runtime;
- AI model/provider adapters;
- durable storage and backups;
- tool/integration adapters;
- owner dashboard and notification path;
- deterministic policy, QA, and audit components.

Selection criteria: actual availability, zero-budget fit unless explicitly approved, Persian quality, reliability, privacy, security, legal/platform terms, maintainability, and ability to meet the source document's acceptance criteria.

## 6. Release boundary

The current repository is an early Python scaffold and policy tests only. It is not yet the autonomous Vitrin system. No live AI execution, Eitaa messaging, customer inbox, or production operations should be claimed until implemented and tested.
