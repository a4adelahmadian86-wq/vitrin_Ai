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

- Linux CI: 230 passed, 3 skipped.
- Windows tests: 233 passed.
- PyInstaller produced the single-file Windows executable; the packaged app passed the 15-second startup smoke test.
- Release asset: 15,148,197 bytes; SHA-256 `d8aca7690da6d273b68a652c6553c17ee4df9f12d48e3660c4d211e7456cb56b`.
- Published by [Windows workflow run 47137717695](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47137717695); [Linux CI run 47137717787](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47137717787) also succeeded.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified. CI does not send a live post.
