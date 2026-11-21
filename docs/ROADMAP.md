# Implementation roadmap

## M0 — Requirements and environment
- [x] Confirm Python availability/version (Python 3.14.10; project requires >=3.11).
- [x] Confirm Windows desktop project location: `%USERPROFILE%\\Desktop\\vitrin\\vitrin_Ai`.
- [ ] Confirm Windows edition/build and architecture.
- [ ] Confirm Firefox installation/version and whether it is available.
- [ ] Confirm runtime data and backup location under the parent `vitrin` folder.
- [ ] Reconcile all technical behavior with the three source documents and the owner's final approval rule.

**Exit:** environment and source-of-truth requirements are mapped; no account access performed.

## M1 — Local application foundation
- [ ] Persistent SQLite task and approval-request storage.
- [ ] Approval queue survives application restart; pending requests have no arbitrary expiry.
- [ ] Exact-content/destination/attachment hash binding and single-use decision records.
- [ ] Windows approval popup with Approve / Reject / Edit.
- [ ] Kill switch and redacted local audit log.
- [ ] Unit and restart/recovery tests.
- [ ] Runtime files and private data stored outside Git.

**Exit:** approval queue and UI work locally in simulation mode; no outbound transport exists.

## M2 — Workflow and ChatGPT handoff
- [ ] Map the specialist workflow and prompt library A-01 to A-15 plus AUX prompts into machine-readable stage definitions.
- [ ] Preserve required inputs, outputs, dependencies, QA gates, and status transitions.
- [ ] Generate structured task packets for ChatGPT web.
- [ ] Provide an owner-driven return/import path for generated artifacts.
- [ ] Run local validation, naming, versioning, packaging, and QA helpers.
- [ ] Continue independent internal tasks while an outbound message awaits owner response.

**Exit:** one complete internal workflow can be run end-to-end with manual ChatGPT web handoff and no outbound send.

## M3 — Browser isolation and read-only prototype
- [ ] Owner creates a dedicated Firefox profile named `Vitrin-AI` (if Firefox is installed and selected).
- [ ] Verify profile path and launch behavior; no personal profile import.
- [ ] Document manual sign-in to Eitaa and ChatGPT.
- [ ] Configure exact origin allowlist and redirect checks.
- [ ] Read-only navigation to an explicitly selected harmless page.
- [ ] No broad scraping, automatic downloads, or screenshots by default.

**Exit:** reproducible read-only demonstration without accessing unrelated chats or personal browser data.

## M4 — Vitrin workflow trial
- [ ] Run one source-defined workflow against a selected Eitaa context, read-only.
- [ ] Read only the minimum content needed.
- [ ] Produce and QA a draft without sending.
- [ ] Verify usefulness, correctness, privacy, and workflow coverage.

**Exit:** draft quality and data minimization validated; no external action.

## M5 — Approval-gated action simulation
- [ ] Generate exact send preview with destination and attachments.
- [ ] Approve, reject, and edit through the Windows popup.
- [ ] Verify payload hash immediately before simulated execution.
- [ ] Test changed text, changed destination, changed attachment, restart, silence, rejection, and double-use.
- [ ] Verify no action occurs unless explicit approval is recorded.

**Exit:** all safety tests pass. Actual Eitaa sending remains disabled.

## M6 — Eitaa feasibility and controlled pilot
- [ ] Verify current official Eitaa documentation, account eligibility, permissions, channel/DM support, rate limits, and terms.
- [ ] Determine whether the owner's account can use an official supported integration.
- [ ] Verify whether notification delivery is actually available; do not promise instant alerts without measurement.
- [ ] If permitted, prepare one self-directed test message with exact preview and explicit approval.
- [ ] Separately measure message delivery, device notification, latency, cost, and reliability.
- [ ] Complete a written risk review before enabling any live adapter.

**Exit:** only a narrowly scoped, one-message-at-a-time pilot may be considered. No bulk or unattended sending.
