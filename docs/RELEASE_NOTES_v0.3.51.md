# Vitrin AI v0.3.51 — Reject legacy mission scopes before consent

## Changed

- The core Groq executor now rejects any mission outside the four supported channel scopes in its shared mission loader, before an approval/consent manifest can be built.
- Historical private-message, project, sales and customer-operation records remain preserved locally, but cannot create a Groq approval prompt or reach the provider through the executor.
- The active scope remains channel management, channel content, content marketing and market research only.
- Owner-facing setup, Eitaa boundaries and smoke-test documentation are synchronized with the current v0.3.51 release.

## Regression coverage

- The scope-guard test now verifies that both `build_approval_manifest` and `execute` reject a legacy private-message mission.
- Existing Web handoff and desktop dispatch tests continue to reject out-of-scope missions.
- Channel research provenance and exact-payload publication approval tests remain in place.

## Verification

- Linux CI: 224 passed, 3 skipped.
- Windows tests: 227 passed.
- PyInstaller produced the single-file Windows executable; the packaged app passed the 15-second startup smoke test.
- Release asset: 15,147,359 bytes; SHA-256 `fba8fe0b6781bed05a9a120cf9d66fe3c8f2ff7af05b4d81b84ccbde01c22b00`.
- Published by [Windows workflow run 47135154860](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47135154860); [Linux CI run 47135154925](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47135154925) also succeeded.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified. CI does not send a live post.
