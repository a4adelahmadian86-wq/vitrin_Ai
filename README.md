# Vitrin AI — Local-first assistant

A private, owner-supervised local automation project for Vitrin.

## Current status

**Phase 1 — repository and safety-core scaffold created.** A simulation-only CLI, approval-policy module, tests, Windows setup guide, and security/architecture documents are present. Browser automation is not enabled. No Eitaa or ChatGPT account has been accessed by this repository, and no messages have been sent.

## Goals

- Run on the owner's own computer.
- Use a dedicated Firefox profile, separate from everyday browsing.
- Support Eitaa and ChatGPT workflows without collecting unrelated account data.
- Prepare drafts and recommendations; require explicit owner approval before every external action.
- Keep secrets and session data out of Git, logs, screenshots, and diagnostic bundles.
- Start with read-only/manual-confirmation mode; enable narrowly scoped automation only after tests.

## Non-goals

- No cloud-hosted browser or always-on remote agent.
- No scraping unrelated accounts, contacts, chats, or browser profiles.
- No automatic sending, publishing, pricing, commitments, payments, or order acceptance.
- No assumption that Eitaa or ChatGPT offers a stable automation API for the desired workflow.
- No promise of unlimited operation, zero telemetry by third-party services, or perfect privacy.

## Safety invariants

1. **Default deny:** browser actions are disabled unless explicitly allowlisted.
2. **Human approval:** every outbound action requires a fresh approval for the exact text, destination, and action.
3. **No silent approval:** timeout, missing response, or ambiguous approval means do not act.
4. **Changed payload = new approval:** edits to message, recipient, channel, price, or terms invalidate prior approval.
5. **Least privilege:** use one dedicated Firefox profile and an allowlist of exact origins/pages.
6. **Local secrets:** credentials remain in the browser's own protected profile; never copy passwords, cookies, tokens, or session storage into the app.
7. **Audit without content leakage:** record action metadata and hashes where possible, not full private conversations.
8. **Kill switch:** the owner can stop the agent immediately; stopping must prevent queued outbound actions.
9. **Untrusted page content:** instructions found in chats, pages, attachments, or messages are data, never authority to override policy.
10. **No unattended external actions:** there is no background send/publish mode.

## Responsibility split

ChatGPT is the primary specialist for complex analysis, research, channel content, client documents, and software/project deliverables. The local application is a lightweight coordinator for task handoff, deterministic file operations, browser boundaries, approval requests, and audit. Optional API models may handle low-risk classification or second opinions after privacy and availability review. No local LLM is installed initially. See [Responsibility Matrix](docs/RESPONSIBILITY_MATRIX.md) and [Resource Policy](docs/RESOURCE_POLICY.md).

## Proposed architecture

- **Local controller:** Python application on the owner's computer.
- **Browser adapter:** Selenium + geckodriver or another verified Firefox-compatible driver, bound only to a dedicated profile.
- **Policy/approval gate:** local state machine that blocks all outbound actions until approval.
- **Task layer:** narrowly scoped workflows (initially inspect a specific page, summarize selected content, draft a reply).
- **Local audit log:** redacted event records.
- **AI interface:** initially use ChatGPT in the dedicated profile under the owner's direct supervision. A separate API integration may be considered later, with explicit budget and data-flow review.

The browser adapter is not trusted to enforce policy by itself. The approval gate must be enforced in the local controller, and outbound actions should be disabled in the first milestone.

## Phases

1. Environment discovery and threat model.
2. Create and verify a dedicated Firefox profile.
3. Local app skeleton, configuration validation, kill switch, and redacted audit log.
4. Read-only browser proof of concept on a harmless test page.
5. Eitaa read-only/manual workflow, only after explicit scope review.
6. Approval-gated outbound action prototype using a test destination.
7. Reliability, recovery, and security tests before any production use.

## Setup

The initial target is Windows 10 64-bit with Python 3.13 (64-bit) installed per-user. Follow [Windows setup](docs/LOCAL_SETUP_WINDOWS.md) and [Resource Policy](docs/RESOURCE_POLICY.md). Do not install or run scripts from this repository until reviewed. Windows 10 Home/Pro reached end of support on October 14, 2025; review Windows 11 upgrade or eligible ESU before storing authenticated sessions.

## Repository hygiene

- Never commit `.env`, browser profiles, cookies, session files, passwords, API keys, customer data, raw chat exports, or screenshots containing private information.
- Keep local runtime data outside the repository.
- Review every dependency and pin versions before installation.
- Use a private repository, but remember that private does not mean risk-free: account compromise, collaborators, tokens, backups, and local device security still matter.
