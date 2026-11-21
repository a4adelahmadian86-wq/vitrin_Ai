# Security baseline

**Status:** Draft baseline, mandatory before implementation.

## Assets to protect
- Eitaa and ChatGPT account credentials and authenticated sessions.
- Private messages, contacts, customer identifiers, financial and order data.
- Local files and browser profiles unrelated to Vitrin.
- Approval records and owner decisions.
- GitHub access token and repository contents.

## Threats
- Prompt injection embedded in messages, pages, files, or web content.
- Accidental action in the wrong account, chat, group, or channel.
- Browser automation selecting the wrong UI element after a layout change.
- Session/profile leakage through logs, screenshots, crash reports, or Git commits.
- Malicious or compromised dependencies and update channels.
- Unauthorized local process, remote access, malware, or another person using the computer.
- Confusion between draft approval and approval to send.

## Required controls
- Dedicated OS user account is preferred; otherwise a dedicated Firefox profile plus OS account protection.
- Firefox profile must be created manually by the owner and used only for Vitrin.
- No importing the personal Firefox profile.
- App binds to localhost only; no LAN listener or inbound network service.
- No telemetry, analytics, or remote error reporting by default.
- No automatic updates or dependency installation without review.
- Exact origin allowlist; deny all unknown domains and redirects.
- No password, cookie, token, local storage, or session storage extraction.
- Outbound browser controls disabled by default.
- Approval object binds to action type, exact destination, exact payload, and expiry; one-time use only.
- Any changed payload or destination invalidates approval.
- Stop button and process termination cancel queued work.
- Redact identifiers and message content from logs.
- Runtime data and browser profile live outside Git repository.
- Backups of sensitive runtime data are disabled unless owner explicitly configures encrypted backups.

## Data-flow rule
The local controller can keep its own processing local, but signing in to Eitaa or ChatGPT still sends data to those service providers under their respective policies. Using ChatGPT's website is not an offline or zero-data-transfer mode. This project must not claim otherwise.

## Incident response
1. Stop the local agent.
2. Do not upload logs or profile data.
3. If a session may be compromised, revoke it through the relevant service and change credentials from a trusted device.
4. Preserve only redacted technical diagnostics.
5. Review Git history if any secret was committed; rotate the secret immediately. Deleting the latest file alone is insufficient.
