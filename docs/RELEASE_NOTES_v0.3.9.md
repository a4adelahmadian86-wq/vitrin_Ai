# Vitrin AI v0.3.9 — zero-cost ChatGPT Web handoff

## Changes
- Replaced the Groq/API-key execution path with the owner's existing ChatGPT Web session in the persistent Firefox profile.
- Added local mission prompt preparation using the saved brief, work outline, and hash-verified supported attachments.
- Added clipboard handoff, visible ChatGPT Web launch, manual response import, and SHA-256-verified Markdown delivery artifacts.
- Added the truthful `waiting_for_web_response` state and audit events; queued scopes are handed off one at a time.
- Removed the Groq client, API-key storage, and background API executor from the active product code.
- Kept exact owner approval requirements for any outbound Eitaa message or publication. This handoff does not send or publish anything.

## Cost and privacy
- No API key, API subscription, paid provider, billing setup, or paid fallback is used.
- The owner must be signed in to ChatGPT Web in Firefox and manually send the prompt and return the response.
- Vitrin does not inspect browser secrets, automate ChatGPT's website, or scrape its output.
- ChatGPT Free usage limits may pause work; missions remain local and no paid route is activated.

## Limitations
- This is a human-mediated browser handoff, not a fully unattended AI agent.
- Firefox, ChatGPT account access, and the Vitrin desktop app must be available.
- PDF and other unsupported attachment formats still fail closed.
- Eitaa inbound reading, outbound sending, publication, external notifications while the app is closed, and scheduled autonomous discovery are not enabled.

## Verification
- Linux CI: 77 passed, 1 skipped.
- Windows test suite: passed.
- Windows portable ZIP built successfully and packaged executable passed startup smoke test.
- Published as GitHub prerelease v0.3.9.
- The owner-machine smoke test is still required for the actual Firefox profile, signed-in ChatGPT session, clipboard flow, and GUI behavior.
