# Vitrin AI v0.3.23

## Owner-verified Eitaa visible-message ingestion

- Before first local inbox ingestion in each app version, Vitrin displays a local preview of up to five visible messages.
- The owner must compare conversation, sender, timestamp and text against the actual Eitaa page.
- Declining the confirmation or receiving an empty visible snapshot writes no inbox records.
- Acceptance is stored locally and scoped to the app version; a new app version requires a fresh sample review.
- The reader remains limited to message-like DOM nodes on the currently visible page.

## Safety and limitations

- This does not verify Eitaa's current DOM selectors or guarantee complete message extraction.
- It does not traverse the full private inbox or enumerate channels.
- It does not read attachments, automate login, access cookies/passwords/tokens, use private APIs, or send messages.
- Keyword triage remains rule-based and is not semantic AI.
- Live selector correctness still requires the owner's test against a harmless conversation.

## Validation

- Linux CI tests passed for the implementation.
- Windows tests and PyInstaller one-file build passed in the pull request workflow.
- Live Eitaa account validation remains an owner-machine acceptance step.
