# Vitrin AI v0.3.64 — Channel-focused publication wording

## Changed

- Replaced legacy project wording in the mission-status message with channel-content mission wording.
- Updated the owner approval window to describe a channel publication and a channel post, rather than a generic external message.
- Updated the approval action label so the owner can see that the decision authorizes publication of the displayed channel post.
- Preserved the v0.3.63 token-fingerprint/settings-revision verification gate for immediate and scheduled publication.

## Verification

- Full Linux CI, Windows tests, PyInstaller one-file packaging and the 15-second packaged-startup smoke test must pass on the exact versioned release commit before publication.
- No credentials are used and no live Eitaa post is sent by CI.
- Live bot permission and public post visibility still require the owner's machine and explicit approval of a harmless test post.
