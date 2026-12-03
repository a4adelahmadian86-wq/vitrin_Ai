# Vitrin AI v0.3.53 — Verify returned media caption

## Changed

- When EitaaYar returns a `caption` field for a file publication, the adapter compares it byte-for-byte as decoded text with the exact approved caption.
- If the returned caption differs, the adapter raises an ambiguous-result error that requires manual inspection; it does not automatically retry the send.
- The EitaaYar connection card continues to show token/destination/verification state accurately and explicitly states that a no-send check does not prove channel admin permission.
- The connection settings display the bot identity returned by `getMe`, without exposing the token.

## Regression coverage

- Added a test where EitaaYar returns a caption different from the approved caption; the adapter must reject the response.
- Existing tests cover exact destination identity, private-destination rejection, timeout ambiguity, token protection and status-state rendering.

## Verification

- Pre-release code commit `9f5cc7ce0a06f94bb220cce6c15cc50a41266aab`: Linux CI 230 passed / 3 skipped; Windows tests 233 passed; PyInstaller build and 15-second packaged-startup smoke test succeeded.
- The versioned v0.3.53 release workflow re-runs CI and the Windows test/build/startup checks before publishing the EXE.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified. CI does not send a live post.
