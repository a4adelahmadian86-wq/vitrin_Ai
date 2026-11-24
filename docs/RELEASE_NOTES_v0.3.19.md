# Vitrin AI v0.3.19

## New: owner-approved Groq mission execution

- Added a direct Groq execution action for a selected mission that is waiting in the local queue.
- The owner must separately confirm that the exact mission title, brief and plan contain only public or anonymized information before the text is sent.
- Existing four provider/privacy/cost consent gates and the locally DPAPI-encrypted API key remain mandatory.
- Missions containing local attachments are blocked from this API route. No local file, customer-private data, confidential content, browser session, cookie, password or token is sent.
- Requests run in a background thread so the desktop interface remains responsive.
- Successful responses are stored as versioned Markdown deliveries with model name, token usage, SHA-256 and an audit event.
- The delivery is explicitly labeled AI-generated and unverified. The owner must review claims and sources before relying on it.
- Duplicate execution of a completed mission is blocked.

## Important limitations

- No Groq account, API key, ZDR setting, Free-tier status, regional network reachability or live Persian quality benchmark has been verified by the project maintainers.
- The new executor is a single-request model call, not a multi-agent autonomous orchestrator.
- It does not browse the web, read Eitaa, send messages, publish content, place orders, make payments or take other external actions.
- Missions with attachments continue through the existing owner-mediated browser handoff.
- No paid fallback, billing setup or provider switching is implemented.

## Validation

- Linux CI test suite passed.
- Windows test suite passed.
- PyInstaller one-file packaging passed.
- Packaged Windows executable 15-second startup smoke test passed in GitHub Actions.
- These CI checks do not replace the owner's live synthetic-only Groq connection and privacy acceptance test.
