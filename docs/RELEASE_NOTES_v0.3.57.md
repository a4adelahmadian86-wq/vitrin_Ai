# Vitrin AI v0.3.57 — Remove retired Groq models

## Changed

- Production Groq model selection is now limited to openai/gpt-oss-120b and openai/gpt-oss-20b.
- Removed llama-3.1-8b-instant and llama-3.3-70b-versatile, which Groq's official deprecation history says were shut down on 2026-08-16.
- Qwen 3.8 27B remains outside production selection because Groq currently lists it among Preview models.
- Legacy settings containing retired, Preview-only or unknown model IDs fail closed to GPT-OSS 120B.
- The model selector remains read-only. The existing four privacy/cost consent gates, DPAPI key storage, public/anonymized data restriction and no-paid-fallback behavior remain unchanged.

## Regression coverage

- The production allowlist is asserted to contain exactly GPT-OSS 120B and GPT-OSS 20B.
- Tests reject retired Llama IDs, Qwen Preview and arbitrary model identifiers.
- Tests confirm retired/unknown saved settings fall back to the primary model.
- The explicit evaluation path remains separate from production model selection.

## Official model-status sources

- https://console.groq.com/docs/models
- https://console.groq.com/docs/deprecations
- https://console.groq.com/docs/rate-limits

## Verification

- Linux CI: 242 passed, 3 skipped (run https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47312960687).
- Windows tests: 245 passed; PyInstaller packaging and the 15-second packaged-startup smoke test succeeded (run https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47312960672).
- Published EXE: 15,149,244 bytes; SHA-256 355139a11e1fcc7be13cafd3a6f99b1c6047cbb46b66c1c110a34fa706545eb8.
- Passing CI does not verify the owner's Groq account tier, ZDR setting, live network reachability or Persian output quality.
- Groq remains optional; ChatGPT Web remains the primary manual handoff.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified.
