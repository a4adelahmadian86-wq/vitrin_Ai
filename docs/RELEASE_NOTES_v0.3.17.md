# Vitrin AI v0.3.17 — Privacy-gated AI provider pilot

## What changed

- Added a Groq API adapter with a fixed HTTPS endpoint and strict model allowlist.
- Added four explicit owner-controlled gates: provider authorization, Free-tier-only commitment, owner-confirmed Zero Data Retention (ZDR), and acceptance of U.S. cloud processing.
- API keys are encrypted for the current Windows user with Windows DPAPI and stored outside the repository and SQLite.
- The adapter rejects customer-private and confidential data classes, does not log prompt/response bodies, and blocks redirects to prevent authorization headers being forwarded to another host.
- A rate-limit or provider error stops the request. There is no retry, provider fallback, paid model, billing setup, or automatic upgrade.
- GPT-OSS 120B is the provisional production candidate for all quality-sensitive task types. Qwen 3.8 27B is Preview and evaluation-only.
- Added an owner-facing setup panel, direct Groq Console links, and a synthetic Persian comparison report.

## Important limitations

- This release does **not** connect Groq to mission execution. ChatGPT Web remains a manual handoff.
- No Groq account, API key, ZDR setting, billing tier, or live network connection was verified during the build.
- The owner must complete the one-time account/ZDR/key setup and run the synthetic Persian benchmark before any further integration decision.
- Only public or anonymized data is accepted by the current adapter. Customer-private and confidential data remain blocked.
- Qwen Preview is not eligible for production routing even if it scores better in the initial comparison.
- This is a provider-onboarding and evaluation release, not a claim that Vitrin is now an autonomous business operator.
- Eitaa reading/sending and outbound actions remain disabled/unverified as before.

## Validation

Windows CI runs the complete test suite, including a Windows DPAPI encryption/decryption round-trip, builds the one-file executable, and performs a packaged startup smoke test. Live provider quality and owner-account configuration are outside CI.
