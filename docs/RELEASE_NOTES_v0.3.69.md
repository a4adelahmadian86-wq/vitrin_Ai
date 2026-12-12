# Vitrin AI v0.3.69 — Firefox profile and first-run mission workflow

## Owner-visible changes

- Uses the owner's existing default Firefox profile when no profile has been explicitly saved; preserves the isolated Vitrin-AI profile as a fallback only when no unambiguous existing profile is available.
- Adds a visible «اتصال Firefox» tab inside the reachable AI settings notebook, with profile selection, refresh, save and Firefox Profile Manager controls.
- Explains the controlled-launch requirement: if the selected profile is already open in ordinary Firefox without Marionette enabled, close all windows for that profile once so Vitrin can reopen the same profile with its local control bridge.
- Requests explicit one-time ChatGPT Web consent before opening Firefox for public research, avoiding the previous long delay followed by no visible submission.
- If consent is accepted, saves it and starts visible ChatGPT automation. If declined, keeps the manual clipboard/import workflow without saving consent.
- Stops the mission immediately if Firefox cannot open the selected profile, instead of continuing to ChatGPT and producing a second confusing failure.
- Keeps publication approval unchanged: the AI result is saved as a local draft; no Eitaa post is sent without the owner's final approval.

## Privacy and safety

- The owner signs in manually. Vitrin does not read Firefox cookies, passwords, browser storage or session tokens.
- Only the visible page in the explicitly selected Firefox profile is automated.
- Mission text, channel profile, public research evidence and owner-selected attachment text are sent to ChatGPT only after the explicit one-time consent.
- Same-model review is not independent fact verification. Owner review remains required.
- No paid API or automatic billing path is added.
- If Firefox cannot be controlled or ChatGPT's visible composer/send control cannot be verified, execution fails closed.
- Private inbox, personal messages and client-project execution remain outside the active product scope.

## Verification

- Exact PR head `9111fd131ccf060700d6c3ecf7a16fda14026ade`: Windows tests 555 passed / 1 skipped; PyInstaller one-file build succeeded; packaged EXE remained running through the 15-second startup smoke test (workflow run [48975934042](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/48975934042)).
- These checks validate repository tests and packaging, not the owner's live authenticated ChatGPT session, current ChatGPT DOM, desktop feel on the owner's device, EitaaYar bot permissions, media upload or public channel delivery.
- The release is a Preview for controlled owner acceptance, not a claim that live external integrations have been independently verified.
