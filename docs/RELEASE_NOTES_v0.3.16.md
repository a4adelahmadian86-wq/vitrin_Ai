# Vitrin AI v0.3.16 — supervised Eitaa inbox pilot

## Changes
- Add a local Firefox Marionette client using the installed Firefox binary and the dedicated Vitrin-AI profile.
- Add an owner-triggered Eitaa Web page check that reads candidate visible message nodes only from the official Eitaa Web origin.
- Add a local SQLite inbox with deduplication, initial Persian keyword triage, and review states.
- Add a Persian UI section to launch the controlled Firefox profile, trigger a visible-message read, inspect a small preview, and mark local records reviewed.
- Keep outbound messaging disabled. No message is sent by this release.

## Important limitations
- This is an experimental supervised pilot, not a verified Eitaa integration.
- The DOM selectors are compatibility candidates and have not been validated against the owner's authenticated Eitaa account. The first owner-machine test must compare sender, conversation, message text and IDs against a harmless test conversation.
- Only currently visible message-like nodes in the active page are inspected. There is no automatic traversal of all private conversations, channel discovery, background polling, attachment support, or channel ingestion yet.
- Persian triage is keyword-based, not semantic AI. It must not be treated as a definitive interpretation or used to send a response automatically.
- Firefox must be launched in controlled mode with the dedicated Vitrin-AI profile. Close any existing Firefox window using that profile first. The personal/default profile is not selected or modified.
- Inbox records are stored locally in the Vitrin SQLite database. No message content is sent to ChatGPT or another external AI service.

## Validation
- GitHub CI runs the full Python test suite and compile checks.
- Windows workflow runs the test suite, builds the portable EXE, and performs a packaged startup smoke test before publishing this preview.
- Live Firefox/Eitaa compatibility still requires the owner's Windows machine and an authenticated test session.
