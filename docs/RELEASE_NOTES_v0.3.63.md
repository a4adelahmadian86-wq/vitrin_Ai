# Vitrin AI v0.3.63 — Revalidate token-bound verification at send time

## Changed

- Reuse the token-fingerprint and settings-generation verification gate at the point of immediate publication, not just when saving settings or displaying connection status.
- Reuse the same gate again when dispatching scheduled publication, so a stale channel-only marker cannot authorize a send after token replacement.
- Keep the exact token/channel verification bound to the generation that completed the no-send check.
- Extend immediate and scheduled publication tests to cover token replacement after an earlier successful verification.
- Preserve the no-duplicate-send marker, exact payload approval, QA, media hashes, schedule expiry and DST-safe local-time conversion.

## Verification

- Linux CI on the final code commit: 251 passed, 3 skipped.
- Windows tests, PyInstaller packaging, and the 15-second packaged-startup smoke test must pass on the final versioned commit before publication.
- No credentials were used and no live channel post was sent during development.
- The no-send check does not prove bot admin permission or actual publication visibility; owner-machine test publication remains a separate acceptance gate.
