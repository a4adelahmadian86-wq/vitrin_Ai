# Eitaa inbox integration — engineering status

## What this increment adds

- A dependency-free Firefox Marionette socket client. It talks only to the local
  Firefox remote-control endpoint on loopback; it does not inspect Firefox
  profile files or extract credentials, cookies, tokens, or session databases.
- A page guard that refuses to inspect pages outside
  `https://web.eitaa.com/`.
- A visible-DOM message snapshot parser with bounded message text.
- A transparent Persian keyword triage function. It is explicitly a rules
  engine, not semantic AI and not a substitute for human review.
- Protocol, parsing, and triage unit tests.

## What is not yet proven / enabled

This code is an integration foundation, **not a verified Eitaa connector**.
The selectors in `VISIBLE_MESSAGES_SCRIPT` are compatibility candidates and
have not been validated against a live authenticated Eitaa Web session. Eitaa
may render different markup for private chats, groups, and channels, and may
change it without notice. The current desktop UI is not yet wired to this
module. No background polling, local inbox persistence, channel enumeration,
message sending, or attachment handling is enabled by this increment.

Before enabling message ingestion, run a supervised compatibility test on the
owner's machine using the dedicated Vitrin-AI Firefox profile and a test
conversation. Verify that each extracted message maps to the correct
conversation, sender, timestamp, and message ID, and that no unrelated page
content is captured. Do not use real customer conversations for initial tests.

## Safety boundaries

- Never automate login or read browser secrets.
- Never send a message automatically. Sending remains disabled until a
  separate transport is implemented, tested, and gated by approval of the
  exact destination, text, and attachment hashes.
- Never treat keyword classification as deep understanding. Ambiguous messages
  must be marked for human review.
- Do not forward customer content to ChatGPT Web or another third party without
  a separately documented owner decision and privacy review.
- If Firefox remote control is unavailable, fail visibly; do not silently fall
  back to scraping, profile inspection, or another browser.

## Acceptance gates for the next increment

1. Launch the installed Firefox with Marionette enabled on loopback using only
   the Vitrin-AI profile, while leaving the personal/default profile untouched.
2. Connect to an authenticated Eitaa Web test session without reading secrets.
3. Validate private-chat selectors and channel selectors independently.
4. Persist deduplicated inbound records locally with source and timestamp.
5. Show Persian status, error, unread counts, and review queue in the owner UI.
6. Prove approval binding to the exact destination and message payload.
7. Keep outbound transport disabled until a live test confirms the approved
   message reaches only the approved destination.

A passing unit-test suite does not satisfy these live acceptance gates.
