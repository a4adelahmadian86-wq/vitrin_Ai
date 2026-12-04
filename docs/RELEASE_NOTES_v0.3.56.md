# Vitrin AI v0.3.56 — Enforce the production model allowlist

## Changed

- Groq production requests now accept only the code-reviewed model allowlist shown in the selector.
- The model selector is read-only; arbitrary model IDs can no longer be typed into the UI.
- The provider rejects unreviewed and Preview-only model IDs when saving production settings.
- A legacy or manually edited unknown model setting fails closed to the primary production model.
- Qwen Preview remains available only through the explicit synthetic evaluation path and cannot be selected for normal mission execution.
- Existing cost/privacy gates remain unchanged: all four owner attestations and the local encrypted key are required; private/confidential data is rejected; there is no provider or paid-tier fallback.

## Regression coverage

- Added tests for rejecting unknown, unreviewed and Preview-only production models.
- Added a test proving a tampered/legacy model setting falls back to the primary model.
- Added coverage that the Preview model remains evaluation-only.

## Verification

- This release is published only after Linux CI, Windows tests, PyInstaller packaging and the packaged-startup smoke test pass.
- Passing CI does not verify the owner's Groq account tier, ZDR setting, live network reachability or Persian output quality.
- Groq remains optional; ChatGPT Web remains the primary manual handoff.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified.
