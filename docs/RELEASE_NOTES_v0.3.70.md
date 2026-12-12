# Vitrin AI v0.3.70 — safety hardening candidate (not ready for owner testing)

This is an engineering candidate based on the released v0.3.69 Preview. It is not a public release and must not be presented as ready for owner-machine acceptance until all repository checks, packaged startup checks, UI review and integration-path checks are complete.

## Changes in this candidate

- Makes approval transitions an atomic SQLite compare-and-swap. Exactly one caller can change a pending approval; the audit event is committed in the same transaction.
- Adds a durable unique publication-claim table. A single approval can reserve at most one outbound attempt across independent database connections and application processes. Existing historical send-started events remain respected.
- Disables generic external-page navigation in the owner's Firefox profile. A Python-side DNS check cannot constrain Firefox's separate DNS resolution, redirects, scripts or subresource requests. Public research now uses a DNS-pinned HTTPS connection to the fixed search endpoint, rejects any redirect, and parses static HTML only; Firefox does not load search pages, result pages, scripts or subresources.
- Keeps the ChatGPT Web path separate from generic browsing: only official ChatGPT/OpenAI origins are allowed, and a redirect outside those origins is rejected. The official OpenAI authentication host is recognized as a sign-in-required page.
- If the owner declines automatic ChatGPT submission, Vitrin no longer opens Firefox for a background research phase first; it moves directly to the clearly labeled manual prompt handoff.
- Treats EitaaYar `getMe` and public-page checks as diagnostics only. Since no documented no-send API method proves destination type, all text/file sends are blocked in both public and internal transport methods before network I/O. The owner-approval publication button and handler are disabled, and old scheduled records are failed locally before token access.
- Updates the approval and connection UI to explain the documented username-based destination check, the bot-permission prerequisite, and the requirement for final owner approval.

## Verification required

- Linux CI and full pytest suite.
- Windows pytest suite.
- PyInstaller one-file EXE build and packaged startup smoke test.
- Review of the exact PR diff and all call sites for publication and browser navigation.
- Further work on desktop interaction quality and the live ChatGPT Web flow. These repository checks cannot establish the owner's authenticated Firefox/ChatGPT DOM behavior or the actual feel of the UI.

## Explicit non-goals

- No private-message or customer-project workflow is re-enabled.
- No test post or file is sent in this candidate. No owner-side publication test should be attempted until a documented no-send channel-type preflight or enforceable channel-only transport is implemented.
- No unsafe generic web-page navigation is re-enabled.
- No paid API or automatic billing path is added.
