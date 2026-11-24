# Eitaa inbox integration — engineering status

## Implemented in v0.3.16 pilot

- Dependency-free Firefox Marionette socket client over loopback.
- Controlled launch of the installed Firefox binary with the dedicated
  Vitrin-AI profile and the documented `--marionette` option.
- Guard against an already occupied local Marionette port.
- Origin guard: page inspection is refused unless the active page is
  `https://web.eitaa.com/`.
- Bounded snapshot of candidate visible message-like DOM nodes.
- Deduplicated local SQLite inbox records, Persian keyword triage, review
  status, and audit events.
- Persian desktop controls to launch the controlled browser, manually read
  the visible page, inspect a small sample, and mark a record reviewed.
- Before first local ingestion in each app version, the owner sees a preview of up to five extracted messages and must explicitly confirm that conversation, sender, timestamp and text match Eitaa. Declining or an empty snapshot stores no messages. Acceptance is stored locally and scoped to the app version.

## Not verified / not implemented

This is an **experimental supervised pilot**, not a verified Eitaa connector.
The selectors in `VISIBLE_MESSAGES_SCRIPT` are compatibility candidates and
have not been validated against a live authenticated Eitaa Web session. The
owner must compare extracted sender, conversation, message text and IDs with a
harmless test conversation before trusting the data.

The reader inspects only the currently visible page. It does not enumerate or
visit every private conversation or channel. Background polling, channel
discovery, complete private inbox ingestion, attachments, semantic AI,
automatic reply generation, and outbound message transport are not enabled.
The classifier is a transparent keyword ruleset, not an LLM.

## Safety boundaries

- Never automate login or read browser profile files, cookies, passwords,
  tokens, or session databases.
- Do not forward customer content to ChatGPT Web or another third party
  without a separately documented owner decision and privacy review.
- Never send a message automatically. Outbound Eitaa messaging remains
  disabled; a future transport must bind approval to the exact destination,
  message text and attachment hashes.
- If Firefox remote control is unavailable, fail visibly. Do not fall back to
  private APIs, profile scraping, or another browser.
- Inbox records are stored in the local Vitrin SQLite database.

## Owner-machine acceptance gates

1. Close any existing Firefox window using the Vitrin-AI profile.
2. In Vitrin, open the Connections section and start the controlled Firefox.
3. Sign in to Eitaa manually and open one harmless test private conversation.
4. Press the read button and compare the shown samples with the exact
   conversation, sender, text and timestamps in Eitaa.
5. Repeat with a test channel only after private-chat extraction is verified.
6. Report any missing, duplicated, or misattributed messages before enabling
   scheduled polling or building channel traversal.

A passing unit-test suite does not satisfy these live acceptance gates.
