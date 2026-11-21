# Proposed architecture

## Product boundary
The central product/business requirement is the approved **شناخت مسئله.md / سند جامع مسئله و نیاز**. This local repository builds a support application around that objective; it must not become a substitute business strategy or an autonomous prompt-execution engine.

## Three separate layers
1. **Business objective** — the problem/needs document defines the outcome, constraints, and success criteria.
2. **ChatGPT execution** — the owner supplies prompts from the execution prompt library to ChatGPT one by one. ChatGPT runs them sequentially, produces the required outputs, and advances toward the objective. The prompt library is not embedded in this application.
3. **Local support application** — manages local workspace/files, task and artifact bookkeeping, deterministic validation, persistent outbound-message approval, and any later validated Eitaa transport.

The specialist workflow is a reference for understanding the process and its quality gates. It is not a mandate to build a prompt registry or have the local bot execute A-01..A-15.

## Components
1. **Desktop launcher** — starts/stops the local app and displays health status.
2. **Local workspace manager** — organizes project files, generated artifacts, versions, and backups within the Vitrin parent folder, outside Git where appropriate.
3. **Task/artifact tracker** — stores task references and deliverable status; does not decide or execute the ChatGPT prompt sequence.
4. **Owner-driven ChatGPT handoff support** — may prepare a convenient place to store supplied prompts and returned files, but the owner manually provides prompts to ChatGPT and returns artifacts. Never scrape sessions, cookies, private storage, or automate response extraction.
5. **SQLite state store** — persists tasks, approval requests, message versions, and audit metadata.
6. **Approval service and Windows popup** — displays exact destination, final message, and attachment details immediately before an outbound message is sent.
7. **Policy engine** — rejects outbound execution unless a single-use approval matches exact destination, content, and attachment hashes.
8. **Eitaa adapter** — disabled until official permissions, account eligibility, permitted destinations, and actual behavior are verified.
9. **Audit writer** — records timestamps, action categories, decisions, outcomes, and hashes; routine logs omit or redact message bodies and personal identifiers.

## Work and approval boundaries
ChatGPT may carry out the substantive work and execute prompts sequentially without asking the owner to approve internal steps. The local application supports file handling and deterministic operations. Do not interrupt for internal approvals.

The only approval popup appears immediately before sending a message to an Eitaa channel or individual recipient. It shows:
- exact destination and account/context;
- complete final message text;
- exact attachments and their hashes/previews;
- action type and unique request ID;
- Approve, Reject, and Edit choices.

No response, closing the popup, app restart, or elapsed time is approval. Pending requests remain persisted until the owner responds; no arbitrary expiry. Approval is single-use and bound to the exact destination, message, and attachment version. Editing creates a new request. Independent internal work continues while a message is pending.

## Initial permitted operations
- Local workspace, file organization, checksums, backups, and deterministic QA.
- Task/artifact bookkeeping for the work ChatGPT performs.
- Drafting and preparing outbound message previews without sending.
- Read-only Eitaa/browser feasibility tests only after explicit scoping and isolation.

## Initially prohibited operations
- Embedding or autonomously executing the A-01..A-15/AUX prompt library as a local prompt engine.
- Any actual Eitaa send/publish action until a separately reviewed adapter and pilot are enabled.
- Bulk messaging or unrelated contact/chat access.
- Broad scraping or downloading attachments automatically.
- Extracting credentials, cookies, tokens, local storage, or ChatGPT session data.
- Payments, transfers, or irreversible non-message transactions.
- Using the owner's everyday browser profile or files outside configured project/runtime paths.

## Failure behavior
Unknown page, unexpected dialog, selector ambiguity, redirect, timeout, changed page structure, or uncertainty about destination/payload => stop. Never retry outbound actions automatically. A kill switch stops the local coordinator. Restart retains pending approvals as pending.

## Local network boundary
No network listener in the initial release. If a local UI server is later needed, bind only to loopback. No public tunnel, port forwarding, cloud relay, or remote-control service.
