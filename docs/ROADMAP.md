# Implementation roadmap

## M0 — Requirements and environment
- [x] Confirm Python 3.14.10 and local repository path.
- [ ] Confirm Windows edition/build and architecture.
- [ ] Confirm local workspace and backup paths under the parent `vitrin` folder.
- [ ] Treat `شناخت مسئله.md` as the business/product source of truth.
- [ ] Record the separation: owner gives execution prompts to ChatGPT one by one; ChatGPT executes them; the local app does not embed or run the prompt library.

**Exit:** scope and boundaries are explicit; no account access performed.

## M1 — Local support application foundation
- [ ] Persistent SQLite storage for local tasks, artifact references, and approval requests.
- [ ] Approval queue survives application restart and has no arbitrary expiry.
- [ ] Exact destination/content/attachment hash binding and single-use decision records.
- [ ] Windows approval popup with Approve / Reject / Edit.
- [ ] Kill switch and privacy-conscious local audit log.
- [ ] Unit and restart/recovery tests.
- [ ] Runtime files and private data stored outside Git.

**Exit:** local support app and approval queue work in simulation mode; no outbound transport exists.

## M2 — Workspace and ChatGPT-assisted execution support
- [ ] Create a clean local workspace structure for outputs of ChatGPT prompt runs.
- [ ] Provide simple manual import/organization of files returned by ChatGPT.
- [ ] Track which user-supplied prompt/run produced each artifact, without embedding the prompt library as executable workflow logic.
- [ ] Add deterministic file validation, naming, versioning, checksums, packaging, and QA helpers.
- [ ] Ensure local support tasks do not interfere with ChatGPT's sequential prompt execution.

**Exit:** ChatGPT can execute the user's prompts sequentially while the local application safely organizes and validates the resulting artifacts.

## M3 — Eitaa feasibility and read-only prototype
- [ ] Verify current official Eitaa documentation, account eligibility, permissions, channel/DM support, rate limits, and terms.
- [ ] Determine whether an official supported integration is available for the owner's account.
- [ ] If browser interaction is required, use a dedicated isolated profile and explicit origin allowlist.
- [ ] Read-only navigation to an explicitly selected harmless context; no broad scraping or automatic downloads.

**Exit:** a reproducible read-only feasibility result exists; no outbound send.

## M4 — Message approval simulation
- [ ] Generate exact send preview with destination and attachments.
- [ ] Approve, reject, and edit through the Windows popup.
- [ ] Verify payload hash immediately before simulated execution.
- [ ] Test changed text, destination, attachment, restart, silence, rejection, and double-use.
- [ ] Verify no action occurs unless explicit approval is recorded.

**Exit:** safety tests pass; actual Eitaa sending remains disabled.

## M5 — Controlled Eitaa pilot (only if officially supported)
- [ ] Complete written legal, technical, account-permission, privacy, and security review.
- [ ] Verify actual message delivery and notification behavior; do not promise instant alerts without measurement.
- [ ] If permitted, run a narrowly scoped self-directed test with exact preview and explicit approval.
- [ ] Measure delivery, latency, cost, and reliability.
- [ ] Keep one-message-at-a-time approval; no bulk or unattended sending.

**Exit:** live sending may be considered only after the owner reviews the evidence and explicitly enables the pilot.
