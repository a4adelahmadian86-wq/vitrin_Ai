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

- Pre-release code commit `aaf5a041872837e74c7262ff399b3d6176352dab`: Linux CI 224 passed / 3 skipped; Windows tests 227 passed; PyInstaller build and 15-second packaged-startup smoke test succeeded.
- The versioned v0.3.51 release workflow re-runs CI and the Windows test/build/smoke checks before publishing the EXE.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified. CI does not send a live post.
