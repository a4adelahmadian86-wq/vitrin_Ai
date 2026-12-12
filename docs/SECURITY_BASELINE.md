# Security baseline

**Status:** Required engineering baseline for Vitrin local coordinator.

## Assets to protect
- Eitaa account credentials and authenticated session.
- ChatGPT account session (used by the owner in the browser; never extracted by the app).
- Private messages, contacts, customer identifiers, financial and order data.
- Local deliverables and browser profiles unrelated to Vitrin.
- Pending message approvals and their exact content/destination hashes.
- GitHub access and repository contents.

## Threats
- Prompt injection embedded in messages, pages, files, or web content.
- Accidental send to the wrong channel or person.
- Browser automation selecting the wrong UI element after a layout change.
- Session/profile leakage through logs, screenshots, crash reports, or Git commits.
- Malicious or compromised dependencies and update channels.
- Confusion between a draft, a pending message, and an actually sent message.

## Required controls
- Prefer a dedicated Windows user account; otherwise use a dedicated Firefox profile protected by the Windows account.
- Never import the owner's personal browser profile.
- App binds to localhost only; no LAN listener or inbound network service.
- No telemetry, analytics, or remote error reporting by default.
- No password, cookie, token, local storage, or session storage extraction.
- No ChatGPT web scraping or automated response extraction.
- Eitaa integration must be limited to explicitly supported pages/actions; deny unknown destinations and redirects.
- Channel media must pass a content-signature check that matches its filename extension and declared MIME type before storage or upload; this is type identification, not full file decoding or malware scanning.
- The only outbound owner-approval gate is immediately before sending an Eitaa channel post. Direct messages are outside the active scope and are not sent.
- Approval binds to the exact destination, exact text, attachment hashes, and one-time request ID.
- A pending request persists until the owner responds; do not expire it because the owner is away.
- A changed message, destination, or attachment invalidates the previous approval.
- Closing the popup, timeout, app restart, or silence never approves.
- Reject or edit must leave the original unsent; an edit creates a new version and approval request.
- Stop button and process termination prevent queued messages from being sent.
- Internal planning, topic choice, research, drafting, file creation, testing, and QA must not trigger approval popups.
- Do not implement payments, transfers, or irreversible non-message transactions in this release.
- Redact identifiers and message bodies from routine logs; store only necessary metadata and hashes.
- Keep runtime data and browser profile outside the Git repository.

## Data-flow rule
Local processing may remain local, but using Eitaa or ChatGPT sends data to those service providers under their respective policies. ChatGPT web is not an offline or zero-data-transfer mode.

## Incident response
1. Stop the local coordinator.
2. Do not upload browser profiles, tokens, cookies, or raw chat logs.
3. If a session may be compromised, revoke it through the relevant service and change credentials from a trusted device.
4. Preserve only redacted technical diagnostics.
5. If a secret was committed, rotate it immediately; deleting the latest file alone is insufficient.
