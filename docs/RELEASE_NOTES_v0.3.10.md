# Vitrin AI v0.3.10 — smoother ChatGPT Web handoff

## Changes
- Automatically focuses the active mission in the mission list after preparing its ChatGPT Web prompt.
- Automatically imports the answer text that the owner explicitly copied from the visible Firefox page when opening the response-import dialog.
- Keeps manual paste available if the clipboard is empty or unavailable.
- Clarifies that browser interaction and response copying remain owner-controlled; no scraping or automated ChatGPT UI control is added.

## Cost and safety
- No API key, paid provider, billing setup, subscription, or paid fallback.
- No browser cookies, passwords, tokens, or private storage are read.
- Outbound Eitaa messages/publications remain disabled and require exact owner approval in any future transport.

## Verification
- Linux CI: 77 passed, 1 skipped.
- Windows test suite passed; PyInstaller portable build and packaged executable startup smoke test succeeded.
- Published as GitHub prerelease v0.3.10.
- Owner-machine smoke test remains required for the actual Firefox profile, signed-in ChatGPT session, clipboard flow and GUI behavior.
