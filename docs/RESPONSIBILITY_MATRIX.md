# Responsibility matrix — Vitrin AI

**Operating rule:** AI performs and manages internal work autonomously. The owner is interrupted for one reason only: to approve or reject a specific outbound message to the Vitrin audience or an individual recipient.

## 1. Autonomous AI responsibilities — no owner approval prompt

| Work | Responsible | Required behavior |
|---|---|---|
| Break the main business objective into goals, sub-goals, milestones, and tasks | ChatGPT | Maintain a coherent goal hierarchy and update priorities from evidence |
| Choose the next task and sequence | ChatGPT | Continue without asking the owner to approve routine internal decisions |
| Market and competitor research | ChatGPT + web research | Record sources, dates, confidence, and evidence gaps |
| Select channel topics and editorial direction | ChatGPT | Optimize for the main business objective, audience needs, and evidence |
| Create content plans, drafts, images, scripts, and content packages | ChatGPT | Prepare complete, quality-checked publication candidates |
| Design and evaluate service/product opportunities | ChatGPT | Research, prototype, test, and document internally; do not publicly promise untested capabilities |
| Analyze incoming requests and assess project fit | ChatGPT | Apply the capability and risk criteria in the source workflow |
| Prepare proposals, estimates, project plans, and customer replies | ChatGPT | Draft internally; no approval prompt merely to create a draft |
| Produce client files and project deliverables | ChatGPT | Create complete artifacts; local tools save, validate, render, test, and package |
| Execute tested internal project steps | ChatGPT + local tools | Track inputs, versions, evidence, time, cost, and failures |
| Quality assurance and revision | ChatGPT + deterministic tools | Iterate until acceptance criteria pass or report a real blocker |
| File/folder management, checksums, logs, task state | Local Python app | Deterministic local work; no model required |
| Project tracking and decision history | Notion + local SQLite | Keep traceable records without interrupting the owner |

## 2. The only owner-approval event

Approval is required only when the system is about to transmit a message externally through the approved Eitaa workflow.

This includes:
- publishing a post or media to the Vitrin channel;
- sending a direct message to a person;
- replying to an incoming user/customer;
- sending an acceptance or rejection message about a project;
- sending a price, proposal, payment-term, schedule, progress, or delivery message.

The popup appears at the point of sending and displays the exact destination and exact payload. The owner can Approve, Reject, or Edit. Edit creates a new version and a new approval request.

No separate approval is requested for:
- choosing a topic or content strategy;
- researching and selecting opportunities;
- creating a content calendar or draft;
- choosing the order of tasks and sub-goals;
- creating or revising files;
- internal project assessment and QA;
- preparing a quote or customer response draft;
- routine internal decisions within the documented objective and constraints.

## 3. Pending approval behavior

- Show the popup immediately when a message is ready to send.
- Persist the pending request until the owner responds; no arbitrary short expiry.
- If the owner is away, keep the message queued and continue unrelated internal work.
- Silence, timeout, closing the popup, or application restart never means approval.
- Approval is one-time and tied to the exact message, destination, and attachment hashes.
- Any edit, changed recipient, changed channel, or changed attachment invalidates the old approval.
- Log request, owner decision, and actual send result without storing unnecessary private conversation content.

## 4. ChatGPT website boundary

ChatGPT is the main reasoning and artifact-generation engine. The local app prepares task packets and uses a user-driven handoff to ChatGPT's website. Do not scrape the ChatGPT session, read cookies, extract private session data, or automate response extraction. The app may organize files returned by the owner and run local deterministic checks.

No paid API is part of the design. Free APIs are optional experiments only and must not become a dependency or receive confidential customer data without a separate privacy review.

## 5. Technical roles

| Component | Role |
|---|---|
| Python 3.14+ | Lightweight local coordinator |
| SQLite | Persistent tasks, queue, versions, and audit metadata |
| Tkinter | Windows always-on-top approval popup |
| ChatGPT web | Main research, reasoning, content, code, and file production |
| Notion | Human-readable project operations and records |
| GitHub | Source code, tests, technical documentation |
| Eitaa | Target channel and direct-message transport; integration must be validated before activation |

No Ollama or local LLM is planned. The first release remains simulation-only until the local tests, popup, Eitaa permissions, and message-specific approval gate are verified.
