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

- Linux CI: 237 passed, 3 skipped (run [47312155730](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47312155730)).
- Windows tests: 240 passed; PyInstaller packaging and the 15-second packaged-startup smoke test succeeded (run [47312155734](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47312155734)).
- Published EXE: 15,149,158 bytes; SHA-256 `bae912e5948a376c5c405e67bf39071440a8c040570eae1722b3c37e004cdd70`.
- Passing CI does not verify the owner's Groq account tier, ZDR setting, live network reachability or Persian output quality.
- Groq remains optional; ChatGPT Web remains the primary manual handoff.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified.


## Follow-up correction in v0.3.57

The v0.3.56 allowlist included two Llama IDs that Groq had retired on 2026-08-16. v0.3.57 removes them and restricts production selection to openai/gpt-oss-120b and openai/gpt-oss-20b, which are listed as active production models in the current Groq model catalogue. See the official [deprecation history](https://console.groq.com/docs/deprecations) and [supported models](https://console.groq.com/docs/models).
