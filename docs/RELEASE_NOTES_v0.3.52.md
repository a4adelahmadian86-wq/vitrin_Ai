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

- Pre-release code commit `f1458a22ef8c947a916b260ca64d4fd9f81738f6`: Linux CI 229 passed / 3 skipped; Windows tests 232 passed; PyInstaller build and 15-second packaged-startup smoke test succeeded.
- The versioned v0.3.52 release workflow re-runs CI and Windows tests/build/startup checks before publishing the EXE.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified. CI does not send a live post.
