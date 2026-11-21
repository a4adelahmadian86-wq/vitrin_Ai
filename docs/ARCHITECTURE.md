# Proposed architecture

## Design principle
Local-first, human-supervised, fail-closed. The local process coordinates work, while the owner remains the authority for every outbound message.

## Components
1. **Desktop launcher** — starts/stops the local app and displays health status.
2. **Local task orchestrator** — runs the approved Vitrin workflow as explicit, resumable task states.
3. **Workflow/prompt registry** — maps stages A-01 through A-15 and AUX prompts to their source documents and required artifacts; it must not replace the specialist workflow with generic assumptions.
4. **ChatGPT handoff manager** — creates structured task packets for owner-driven use of ChatGPT web and organizes returned artifacts. It must not scrape sessions, cookies, private storage, or automate response extraction.
5. **Local file workspace** — keeps project outputs, task packets, logs, and runtime data under the Vitrin parent folder, outside Git where appropriate.
6. **SQLite state store** — persists tasks, approval requests, message versions, and audit metadata.
7. **Approval service and Windows popup** — displays the exact destination, final message, and attachment details immediately before an outbound message is sent.
8. **Policy engine** — rejects outbound execution unless a single-use approval matches the exact destination, content, and attachment hashes.
9. **Eitaa adapter** — disabled until official permissions, account eligibility, permitted destinations, and actual behavior are verified.
10. **Audit writer** — records timestamps, workflow IDs, action categories, decisions, outcomes, and hashes; message bodies and personal identifiers are omitted/redacted from routine logs.

## Autonomous internal operations
The AI may plan, prioritize, research, select topics, draft, create files, run QA, revise, package deliverables, and continue independent work without owner approval prompts. It should request clarification only when a missing fact genuinely blocks safe or correct execution.

## The only owner-approval gate
The popup appears immediately before sending a message to an Eitaa channel or an individual recipient. It must show:
- exact destination and account/context;
- complete final message text;
- exact attachments and their hashes/previews;
- action type, request ID, and relevant consequence;
- Approve, Reject, and Edit choices.

No response, closing the popup, app restart, or elapsed time is approval. Pending requests remain persisted until the owner responds; there is no arbitrary expiry. Approval is single-use and bound to the exact destination, message, and attachment version. Editing creates a new request and invalidates the old approval. Internal tasks continue while a message is pending if independent.

The current build remains simulation-only. A recorded approval must not be represented as a message having been sent.

## Initial allowed operations
- Local task planning and deterministic file operations within the configured Vitrin workspace.
- Creation of ChatGPT task packets and opening the ChatGPT website for owner-driven interaction.
- Read-only browsing only after a dedicated browser profile and explicit allowlist are verified.
- Drafting and preparing outbound message previews without sending.

## Initially prohibited operations
- Any actual Eitaa send/publish action until a separately reviewed adapter and pilot are enabled.
- Bulk messaging or unrelated contact/chat access.
- Reading full account history or scraping pages in bulk.
- Downloading attachments automatically.
- Changing account/security/profile settings.
- Extracting credentials, cookies, tokens, local storage, or ChatGPT session data.
- Payments, transfers, or irreversible non-message transactions.
- Using the owner's everyday browser profile or files outside the configured project/runtime paths.

## Failure behavior
- Unknown page, unexpected dialog, selector ambiguity, redirect, timeout, or changed page structure => stop.
- Browser disconnect or process restart => retain pending approval requests as pending; never auto-approve or silently discard them.
- Any uncertainty about destination, account, attachment, or payload => stop outbound execution.
- Never retry an outbound action automatically.
- A kill switch must stop the local coordinator and prevent queued messages from being sent.

## Local network boundary
The app should not expose a network listener in the initial release. If a local UI server is later needed, bind only to loopback. No public tunnel, port forwarding, cloud relay, or remote-control service.
