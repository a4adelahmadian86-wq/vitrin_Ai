# Vitrin AI v0.3.63 — Enforce token-bound verification on every publication path

## Changed

- Route immediate approved EitaaYar sends through the same token-fingerprint and settings-revision verification gate used by schedule creation.
- Route scheduled dispatch through that same gate immediately before network I/O.
- Remove remaining channel-only checks that could accept a legacy verified-channel setting without proving that the current saved token was the one tested.
- Preserve the no-send verification generation, stale-worker rejection, exact owner approval, QA, content/media hash checks, expiry and no-automatic-retry behavior.

## Verification

- Regression coverage exercises immediate and scheduled publication when only a legacy channel verification exists; both must fail closed.
- The successful immediate-send test uses a matching token fingerprint and settings revision.
- Full Linux CI and Windows tests/package/startup smoke test must pass on the exact release commit before publication.
- No credentials were used and no live Eitaa post was sent during development.
- The no-send check still does not prove bot admin permission or actual publication visibility; owner-machine test publication remains a separate acceptance gate.
