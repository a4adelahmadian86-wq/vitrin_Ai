# Implementation roadmap

## M0 — Requirements and environment
- [ ] Confirm OS edition/version and architecture.
- [ ] Confirm Firefox version and install path.
- [ ] Confirm Python availability/version.
- [ ] Decide whether a separate Windows user account is feasible.
- [ ] Confirm local storage path and backup expectations.
- [ ] Define exact first workflow (read-only).

**Exit:** environment is known; no account access performed by agent.

## M1 — Firefox isolation
- [ ] Owner creates a dedicated Firefox profile named `Vitrin-AI`.
- [ ] Verify profile path and launch behavior.
- [ ] Confirm no personal profile data was imported.
- [ ] Document manual login to Eitaa and ChatGPT.
- [ ] Confirm exact domains to allowlist.

**Exit:** agent launches only the dedicated profile and cannot use personal profile.

## M2 — Local safety core
- [ ] Configuration schema and validation.
- [ ] Fail-closed policy engine.
- [ ] Kill switch.
- [ ] One-time approval records with exact destination and payload hash.
- [ ] Redacted local audit log.
- [ ] Unit tests for denied actions and stale approvals.

**Exit:** all outbound actions are blocked by tests unless exact approval is valid; initial app still runs in simulation mode.

## M3 — Read-only browser prototype
- [ ] Browser adapter using a reviewed Firefox-compatible driver.
- [ ] Domain allowlist and redirect checks.
- [ ] Read-only navigation to a harmless test page.
- [ ] No broad page scraping, downloads, or screenshots by default.
- [ ] Browser disconnect and unexpected-page tests.

**Exit:** reproducible read-only demonstration.

## M4 — Vitrin workflow trial
- [ ] Owner chooses one specific Eitaa page/chat.
- [ ] Read only the minimum content needed.
- [ ] Produce a draft without sending.
- [ ] Owner reviews data minimization and correctness.

**Exit:** useful draft quality validated; no external action.

## M5 — Approval-gated action simulation
- [ ] Generate exact send preview.
- [ ] Owner approves exact payload.
- [ ] Verify payload hash and destination.
- [ ] Simulate action; do not click Send.
- [ ] Test changed text, changed destination, expiry, restart, and double-use.

**Exit:** safety tests pass. Actual sending remains disabled pending separate review.

## M6 — Controlled live pilot
Only considered after owner approval of a written risk review, service terms review, and a successful simulation test suite. One action at a time, no bulk operations, no unattended execution.
