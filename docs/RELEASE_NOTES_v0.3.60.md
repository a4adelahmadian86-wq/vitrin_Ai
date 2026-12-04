# Vitrin AI v0.3.60 — Require verified channel before scheduling

## Changed

- Added a fail-closed check before a scheduled channel publication can be created.
- Scheduling now requires a locally saved EitaaYar token, an exact match with the configured public channel, and a successful no-send connection/channel verification for that same channel.
- If the no-send check has not succeeded, the scheduling flow stops before the owner can confirm a scheduled publication.
- Preserved the separate explicit owner confirmation for the exact scheduled payload and the existing QA, media-hash, expiry and no-automatic-retry safeguards.
- Retained the v0.3.58 official `sendDocument` media-upload correction and v0.3.59 accurate UI guidance.

## Verification

- Linux CI: 246 passed, 3 skipped on the release branch.
- Windows tests, PyInstaller packaging, and the 15-second packaged-startup smoke test are required on the exact release commit before publication.
- CI/build success does not prove the owner's live bot admin permission or public post delivery. Those still require owner-machine verification.
- No credentials were used and no live channel post was sent during development.
