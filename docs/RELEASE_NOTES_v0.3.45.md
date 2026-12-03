# Vitrin AI v0.3.45 — Single-step approval and channel-only execution guards

## Changed

- The immediate-publication review window already presents the exact destination, full message, and attachment metadata/hashes. The explicit owner Approve/Reject action is now the sole final decision; the redundant second confirmation dialog has been removed.
- The existing provider/privacy consent remains required before Groq can be used. Internal mission planning no longer asks for a duplicate approval after that consent is already stored.
- Active execution is restricted to the four supported channel scopes: channel management, channel content, content marketing, and market research.
- Legacy non-channel missions remain in the local database for preservation, but are hidden from the active mission list and rejected by both Groq execution and ChatGPT Web dispatch.
- Automatic continuation after a ChatGPT Web response now selects only supported channel missions.
- An invalid UI scope fallback now defaults to channel management rather than the retired whole-business scope.

## Verification

- Linux CI: 201 passed, 3 skipped.
- Windows test suite: 204 passed.
- PyInstaller produced the single-file Windows executable.
- The packaged executable passed the 15-second startup smoke test.
- The successful Windows workflow uploaded the executable artifact.
- Live authenticated EitaaYar delivery to the owner's real channel remains unverified. The release is therefore a preview; no live message was sent during CI.
