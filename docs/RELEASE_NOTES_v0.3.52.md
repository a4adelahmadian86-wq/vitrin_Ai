# Vitrin AI v0.3.52 — Truthful EitaaYar connection status

## Changed

- The channel-connection card no longer shows a generic, misleading "automatic channel connection inactive" message.
- It now distinguishes: no local token, token saved without a channel, destination saved but no-send verification still required, and successful `getMe` plus public-channel check.
- The successful no-send state explicitly says that bot admin permission and live publication are not proven. Exact-payload owner approval remains required for every post.
- The EitaaYar settings result now displays the bot username (or ID when no username is returned) together with the public post count. It never displays the token.
- Eitaa Web/Firefox diagnostics remain separate from EitaaYar API publication.

## Regression coverage

- Added UI-state tests for the four connection states and for safe invocation before the connection tab exists.
- Existing EitaaYar API tests continue to cover token handling, public-channel identity checks, and exact-payload publication.

## Verification

- Linux CI: 229 passed, 3 skipped.
- Windows tests: 232 passed.
- PyInstaller produced the single-file Windows executable; the packaged app passed the 15-second startup smoke test.
- Release asset: 15,147,616 bytes; SHA-256 `5dd81c7d8e5b0a1580a23ffacad21563a877bb93ce86d4dfd94c2e479cbd384b`.
- Published by [Windows workflow run 47136450183](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47136450183); [Linux CI run 47136449954](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47136449954) also succeeded.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified. CI does not send a live post.
