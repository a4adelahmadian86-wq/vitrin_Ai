# Vitrin AI v0.3.48 — Tightened public-channel identity verification

## Changed

- The public Eitaa reader now accepts a post card only when its `data-post` owner matches the requested channel username. A page containing another channel's embedded posts cannot satisfy channel verification.
- Saving EitaaYar connection settings is covered by a regression test: it clears the previously verified-channel marker, so a changed or re-saved destination must pass the no-send connection test again.
- The EitaaYar publication boundary remains limited to public channel usernames, a successful public-page check, and API responses identifying the same username with `chat.type=public`.
- Numeric IDs, private-chat responses, missing/mismatched chat identity, and unverified destinations are rejected for both immediate and scheduled publication.
- Previous protections remain: single owner approval, background sending, durable no-retry marker, and execution-boundary guards for legacy non-channel missions.

## Verification

- Linux CI: 214 passed, 3 skipped.
- Windows test suite: 217 passed.
- PyInstaller produced the single-file Windows executable.
- The packaged executable passed the 15-second startup smoke test.
- The successful Windows workflow uploaded the executable artifact.
- Live authenticated EitaaYar delivery to the owner's real channel remains unverified. This is a preview release; no live message was sent during CI.
