# Vitrin AI v0.3.68 — interactive desktop and ChatGPT Web execution candidate

## Owner-visible changes

- Retains the approved channel-content navigation and mission scopes.
- Improves desktop responsiveness by running Firefox/ChatGPT connection checks and mission execution away from Tk's UI thread, with progress and cancellation feedback.
- Adds owner-consented visible ChatGPT Web execution through the dedicated Firefox profile.
- Verifies the selected Firefox profile and official ChatGPT origin, detects the visible composer, submits the prepared mission prompt, and captures only new assistant response text after generation stops and the text stabilizes.
- Keeps manual owner sign-in; does not read passwords, cookies, browser storage, session tokens or previous conversation text.
- Keeps a manual clipboard/import fallback when automatic execution is disabled or unsupported.
- Saves the received response as a local draft; it does not publish to Eitaa. Exact final channel publication remains behind the existing owner approval gates.

## Safety and limitations

- The one-time consent explicitly discloses that mission text and owner-selected attachment text are sent to ChatGPT.
- ChatGPT's page structure can change; CI tests simulate the browser and cannot guarantee compatibility with the live authenticated account.
- Same-model self-review is not independent fact verification. Owner review remains required.
- No paid API or automatic billing path is added.

## Verification

- This is a technical Preview, not owner-accepted product readiness. The automated checks do not prove a live signed-in ChatGPT session, the current ChatGPT page DOM, a polished interactive desktop session, or live EitaaYar publishing.

- Linux CI for candidate commit `cd8b12441a919da15a18f2f9f0fe1a98a287545c`: 544 passed, 3 skipped.
- Exact `main` release commit `19d8b16920b11ea7b8eddf7652e673e94773daa6`: Linux CI 545 passed / 3 skipped; Windows tests 547 passed / 1 skipped; PyInstaller one-file build succeeded; packaged EXE remained running through the 15-second startup smoke. A GitHub Preview release was published.
- Owner-machine GUI, Firefox session, live ChatGPT and EitaaYar publication acceptance remain separate checks.
