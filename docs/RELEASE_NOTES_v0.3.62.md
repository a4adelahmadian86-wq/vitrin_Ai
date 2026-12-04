# Vitrin AI v0.3.62 — Bind EitaaYar verification to exact settings

## Changed

- Bind a successful no-send EitaaYar verification to the SHA-256 fingerprint of the exact DPAPI-protected token that was tested, without storing or displaying the token.
- Track a monotonically increasing verification revision. Saving/replacing the token or channel invalidates the previous verification and advances the revision.
- Ignore delayed verification results when settings have changed or a newer verification attempt has started; an older worker can no longer restore a stale green state.
- Require the current token fingerprint, configured public channel, verified channel and verification revision to match before creating or dispatching a publication.
- Existing installations must run the no-send verification again once after upgrading; old channel-only verification records are intentionally not trusted.

## Verification

- Regression tests cover token replacement, stale asynchronous verification completion, settings invalidation and the normal successful no-send path.
- Full Linux CI and Windows tests/package/startup smoke test must pass on the exact release commit before publication.
- No credentials were used and no live channel post was sent during development.
- The no-send check still does not prove bot admin permission or actual publication visibility; owner-machine test publication remains a separate acceptance gate.
