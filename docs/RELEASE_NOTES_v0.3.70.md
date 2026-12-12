# Vitrin AI v0.3.70 — channel-content safety candidate (not ready for owner testing)

This is an engineering candidate based on the released v0.3.69 Preview. It is not a public release and must not be presented as ready for owner-machine acceptance until all repository checks, packaged startup checks, exact diff review and desktop interaction review are complete.

## Changes in this candidate

- Makes approval transitions an atomic SQLite compare-and-swap. Exactly one caller can change a pending approval; the audit event is committed in the same transaction.
- Adds a durable unique publication-claim table. A single approval can reserve at most one outbound attempt across independent database connections and application processes. Existing historical send-started events remain respected.
- Disables generic external-page navigation in the owner's Firefox profile. Public research uses a fixed DNS-pinned HTTPS search endpoint, rejects private/reserved DNS answers and redirects, and parses bounded static HTML only. Firefox does not load search-result destinations, scripts or subresources.
- Keeps ChatGPT Web navigation separate from generic browsing: only official ChatGPT/OpenAI origins are allowed, and a redirect outside those origins is rejected. The official OpenAI authentication host is recognized as a sign-in-required page.
- If the owner declines automatic ChatGPT submission, Vitrin moves directly to the clearly labeled manual prompt handoff without opening Firefox for background research first.
- Verifies that the exact new user prompt appears in the visible ChatGPT conversation before waiting for or importing an assistant response. If filling the composer cannot be verified, no send occurs. Immediately before clicking Send, the page script checks that the visible composer still contains the exact expected prompt; stale or mismatched text is never submitted.
- Adds a strict EitaaYar destination workflow. A no-send diagnostic calls only `getMe` and checks the public Eitaa page. Because this does not prove API destination type or bot admin permission, the owner must attest that the exact username is registered in the EitaaYar panel's channel list and is the intended public channel (not a group or personal account). The attestation is tied to the exact username, settings generation and token fingerprint; editing the token or destination clears it.
- Restores immediate EitaaYar text/file publication only behind the current diagnostic, owner attestation, unique matching QA-approved draft, exact payload/media hashes, atomic approval transition and durable one-shot SQLite send claim. The final approval window displays the exact destination, full text and attachment hashes. Only the owner's explicit final approval starts the network request.
- EitaaYar response validation requires the returned `chat.type=public` and exact same username. Network errors or mismatched responses are treated as ambiguous and never retried automatically.
- Keeps scheduled outbound publication disabled; the local calendar remains for editorial planning only.
- Adds cross-connection concurrency tests, fail-closed browser tests, exact-prompt-before-send tests, EitaaYar transport tests and approval/attestation regression tests.
- Documents the official provider PDF's method-index discrepancy: the index lists `sendDocument`, while the detailed upload section describes `sendFile`. Vitrin uses the detailed `sendFile` method and never tries an alternate method after failure.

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
