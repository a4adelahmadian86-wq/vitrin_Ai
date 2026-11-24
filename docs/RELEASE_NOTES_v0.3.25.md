# Vitrin AI v0.3.25

## Groq Free-tier request budgeting

- Cap prior-stage artifact context at 10,000 characters per request.
- Cap generated output at 1,800 tokens per stage.
- Keep the 15-stage whole-business workflow, stage persistence, resume behavior and two-attempt cap unchanged.
- Preserve the no-paid-fallback and no-automatic-provider-switch policy.

The request budget creates headroom under the documented Free-tier token-per-minute limits; it does not guarantee that Groq will never return a rate-limit response. A run remains resumable after a failed stage.

## Validation

- Linux CI: 123 passed, 3 skipped.
- Windows test suite passed.
- PyInstaller one-file Windows build passed.
- No live Groq account or network acceptance is claimed.
