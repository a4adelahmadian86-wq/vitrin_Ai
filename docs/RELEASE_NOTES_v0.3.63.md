# Vitrin AI v0.3.63 — Revalidate token-bound verification at send time

## Changed

- Reuse the token-fingerprint and settings-generation verification gate at the point of immediate publication, not just when saving settings or displaying connection status.
- Reuse the same gate again when dispatching scheduled publication, so a stale channel-only marker cannot authorize a send after token replacement.
- Keep the exact token/channel verification bound to the generation that completed the no-send check.
- Extend immediate and scheduled publication tests to cover token replacement after an earlier successful verification.
- Preserve the no-duplicate-send marker, exact payload approval, QA, media hashes, schedule expiry and DST-safe local-time conversion.

## Verification

- Linux CI on the final code commit: 251 passed, 3 skipped.
- Windows tests on the final release commit: 253 passed, 1 skipped. PyInstaller one-file packaging and the 15-second packaged-startup smoke test passed; the Windows release workflow completed successfully.
- Published asset: `Vitrin.exe`, 15,152,941 bytes; SHA-256 `e173987c9e23b878ae891b06571b455eb6b28e77e7de5208b0ff1ca6caac6ca4`.
- Linux CI run 47329222568: 251 passed, 3 skipped; Windows build/release run 47329222953 completed successfully.
- No credentials were used and no live channel post was sent during development.
- The no-send check does not prove bot admin permission or actual publication visibility; owner-machine test publication remains a separate acceptance gate.
