# Vitrin AI v0.3.70 — channel-content safety candidate (not ready for owner testing)

This is an engineering candidate based on the released v0.3.69 Preview. It is not a public release and must not be presented as ready for owner-machine acceptance until all repository checks, packaged startup checks, exact diff review and desktop interaction review are complete.

## Changes in this candidate

- Makes approval transitions an atomic SQLite compare-and-swap. Exactly one caller can change a pending approval; the audit event is committed in the same transaction.
- Adds a durable unique publication-claim table. A single approval can reserve at most one outbound attempt across independent database connections and application processes. Existing historical send-started events remain respected.
- Disables generic external-page navigation in the owner's Firefox profile. Public research uses a fixed DNS-pinned HTTPS search endpoint, rejects private/reserved DNS answers and redirects, and parses bounded static HTML only. Firefox does not load search-result destinations, scripts or subresources.
- Keeps ChatGPT Web navigation separate from generic browsing: only official ChatGPT/OpenAI origins are allowed, and a redirect outside those origins is rejected. The official OpenAI authentication host is recognized as a sign-in-required page.
- If the owner declines automatic ChatGPT submission, Vitrin moves directly to the clearly labeled manual prompt handoff without opening Firefox for background research first.
- If the controlled Firefox profile cannot be opened, Vitrin still copies the exact mission prompt to the clipboard and shows a manual handoff instruction instead of silently stopping.
- Serializes complete Firefox operations through one nonblocking lock because ChatGPT Web and Eitaa Web share the same profile/Marionette bridge. A second browser task receives a clear busy message rather than racing the active tab/session.
- Adds a local “Copy post text” action in the content library while EitaaYar delivery is disabled; the UI clearly states that attached media must be uploaded manually.
- Verifies that the exact new user prompt appears in the visible ChatGPT conversation before waiting for or importing an assistant response. If filling the composer cannot be verified, no send occurs. Immediately before clicking Send, the page script checks that the visible composer still contains the exact expected prompt; stale or mismatched text is never submitted.
- Keeps EitaaYar diagnostic-only. The no-send diagnostic calls only `getMe` and checks the public Eitaa page; neither proves API destination type or bot admin permission. The owner-attestation control is disabled and saving settings clears legacy attestation markers.
- Hard-disables all EitaaYar text/file publication. The UI approval button is disabled, direct approval attempts are rejected before the approval state changes, the direct publication entry point returns before database claims/token access/network I/O, and the low-level API allowlist permits only `getMe`. A fixed `OUTBOUND_PUBLICATION_ENABLED = False` capability flag gates every publication entry point.
- Historical scheduled records are stopped locally before token access or network I/O. The local calendar remains for editorial planning only.
- Issue #146 remains open: the official provider documentation does not define a no-send destination-type preflight or a channel-only transport guarantee. No live send is attempted in this candidate.
- Keeps scheduled outbound publication disabled; the local calendar remains for editorial planning only.
- Adds cross-connection concurrency tests, fail-closed browser tests, exact-prompt-before-send tests, EitaaYar transport tests and approval/attestation regression tests.
- Moves SQLite-backed mission/profile reads to the UI owner thread before background research, and gives Groq mission/benchmark workers their own SQLite connections. Thread-start failures restore UI activity state instead of leaving Start disabled.
- Distinguishes ChatGPT failures known to occur before submission from ambiguous post-click outcomes. Only a proven pre-submit failure releases the one-shot reservation; an ambiguous send remains blocked to prevent duplicates.
- Documents the official provider PDF's method-index discrepancy: the index lists `sendDocument`, while the detailed upload section describes `sendFile`. Vitrin does not call either upload method in v0.3.70; the discrepancy remains unresolved until outbound delivery can be proven channel-only and safe.

## Verification required

- Linux CI and full pytest suite.
- Windows pytest suite.
- PyInstaller one-file EXE build and packaged startup smoke test.
- Exact PR diff and all call sites for publication, approval, browser navigation and data export.
- Further desktop interaction review and live ChatGPT Web compatibility work. Automated checks cannot establish the owner's authenticated Firefox session, current ChatGPT DOM selectors, UI responsiveness or actual public post visibility.

## Explicit non-goals

- No private-message, customer-project, inbox or personal-reply workflow is re-enabled.
- No scheduled outbound publication is enabled.
- No paid API or automatic billing path is added.
- No generic external-page navigation is re-enabled.
- Every channel post/file remains a separate owner-approved action; no automatic channel posting is performed.
