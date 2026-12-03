# Vitrin AI v0.3.46 — Non-blocking approved channel publication

## Changed

- Immediate EitaaYar delivery now runs on a background worker so a slow API response does not freeze the desktop interface.
- The durable `eitaayar.send_started` event is committed before network I/O. A duplicate in-process click is blocked, and an ambiguous or interrupted send is never retried automatically.
- The embedded runtime version displayed in the desktop title is synchronized with `pyproject.toml`; a regression test now prevents future version-label drift.
- The UI receives completion/error feedback on the main thread and reports that public visibility must still be checked in Eitaa.
- Existing one-action owner approval, exact payload/destination/hash validation, QA checks, and supported channel-only mission guards remain in place.

## Verification

- Linux CI: 203 passed, 3 skipped.
- Windows test suite: 206 passed.
- PyInstaller produced the single-file Windows executable.
- The packaged executable passed the 15-second startup smoke test.
- The successful Windows workflow uploaded the executable artifact.
- Live authenticated EitaaYar delivery to the owner's real channel remains unverified. This release is a preview; no live message was sent during CI.
