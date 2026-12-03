# Vitrin AI v0.3.55 — Prefill the EitaaYar destination safely

## Changed

- When no EitaaYar destination is configured, the settings field is prefilled from the approved channel profile's public username (`vitrin_Ai`).
- A previously saved destination takes precedence over the profile default.
- The prefilled value is only a convenience: it does not set the verification marker, prove bot admin permissions, or enable sending.
- Exact `getMe` plus public-channel no-send verification and per-post owner approval remain mandatory.
- The first-run channel profile remains seeded only with explicitly approved choices; CTA and format preferences remain blank.

## Regression coverage

- Added tests for profile-derived destination prefill and for a previously saved destination taking precedence.
- Existing status-state tests ensure no-send verification is not presented as publication permission.
- Channel profile tests verify the approved identity, audience, voice, content pillars and prohibited topics while keeping CTA/format fields blank.

## Verification

- Pre-release code commit `360fbf1b6a4ed94d7a09c75f10b8a90c8cc99a31`: Linux CI 232 passed / 3 skipped; Windows tests 235 passed; PyInstaller build and 15-second packaged-startup smoke test succeeded.
- The versioned v0.3.55 release workflow re-runs CI and the Windows test/build/startup checks before publishing the EXE.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified. CI does not send a live post.
