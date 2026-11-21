# Responsibility matrix — Vitrin AI

**Decision status:** Proposed operating model, approved as the default architecture unless the owner changes it.

## Core rule
The local agent is a lightweight coordinator, not the main intelligence or content factory. ChatGPT is the primary specialist for complex reasoning and deliverables. Smaller models are optional assistants for low-risk, repetitive tasks. The owner remains the final authority.

| Work | Primary owner | Supporting role | Notes |
|---|---|---|---|
| Problem framing, strategy, business decisions | ChatGPT | Secondary model critiques assumptions | Owner decides |
| Market research and competitor analysis | ChatGPT + web research | Small model classifies collected evidence | Cite sources; separate evidence from inference |
| Channel topic selection and editorial calendar | ChatGPT | Small model clusters ideas | No publication without approval |
| Channel posts, captions, scripts, content packages | ChatGPT | Secondary model reviews tone/factuality | Owner approves exact final version |
| Client briefs, proposals, reports, documents | ChatGPT | Local tools create folders and validate files | Never promise untested capability |
| Client deliverable files and project artifacts | ChatGPT | Local execution tools save, package, render, and test | ChatGPT authors; local runtime handles deterministic file operations |
| Software/code project generation | ChatGPT | Local Python/test tools execute tests and report errors | Never run unreviewed code against personal files |
| Incoming message classification | Optional API model after privacy review | ChatGPT for ambiguous/high-impact cases | Minimize data; redact identifiers |
| Customer response drafting | ChatGPT | Optional second model for independent review | Draft only until owner approval |
| Order intake and status tracking | Local app + Notion | ChatGPT handles unusual cases | No automatic acceptance or commitment |
| Quality assurance | ChatGPT + deterministic tests | Secondary model review | Test evidence required |
| File naming, folder structure, checksums, packaging | Local Python utilities | None required | Deterministic, lightweight |
| Browser navigation and narrowly scoped Eitaa operations | Local browser adapter | ChatGPT provides instructions/drafts | Read-only first; outbound action blocked by default |
| Outbound messages, publishing, pricing, terms, delivery commitments | Owner approval gate | Local agent may execute only after exact approval | No silence-as-consent; changed payload needs new approval |
| Audit, state, backups | Local app + Notion/GitHub | No model required | Redacted logs; no session data in Git |

## ChatGPT integration boundary
A ChatGPT subscription and OpenAI API usage are billed separately. The local agent must not assume that a ChatGPT web subscription grants API access or API credits. See official billing guidance: https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform

For the initial version:
- ChatGPT is used directly by the owner for complex tasks and deliverable creation.
- The local app prepares structured task packets and handoff prompts.
- The owner submits/continues the task in ChatGPT and saves/returns the resulting artifact to the local handoff folder.
- Do not automate ChatGPT website clicks, scrape its session, or extract cookies/tokens in the first release.
- A direct API connector may be evaluated later only after explicit cost, privacy, availability, and account-region checks.

## Secondary model policy
Gemini API or OpenRouter free models may be tested for low-risk classification, tagging, short summaries, or a second opinion. Free tiers are rate-limited and may have data-use conditions. Do not send confidential customer data or secrets to a third-party model without a documented privacy review and owner approval. Free model availability is not a production SLA.

## Local model policy
No local LLM is installed in the first release. Local inference is optional and depends on actual RAM/GPU/storage. It is not needed for file creation or project generation when ChatGPT is doing the heavy work.

## Escalation rules
Send to ChatGPT or owner when:
- message intent is ambiguous;
- money, pricing, legal terms, privacy, security, or commitments are involved;
- a customer complaint or dispute is detected;
- model confidence is low or outputs disagree;
- a new service or scope is proposed.
