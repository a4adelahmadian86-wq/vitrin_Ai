# Eitaa Web channel connection — v0.3.34

## Product scope

Vitrin is a channel-content assistant. Private inbox reading, customer-message classification, personal replies, and direct messages are not part of the active product workflow. The legacy local inbox tables/code may remain for backward compatibility with older local databases, but the desktop UI no longer exposes or invokes them.

## Implemented connection path

- Vitrin launches the installed Firefox executable with the dedicated `Vitrin-AI` profile and `--marionette` enabled.
- The home screen exposes the connection action directly; the user does not need to find a hidden settings page.
- Vitrin polls the local Marionette endpoint and creates a real WebDriver session before showing the browser bridge as connected.
- The channel diagnostic checks the exact official Eitaa Web origin, document readiness, login-form presence, application-shell presence, visible chat-header metadata, and presence-only composer state.
- The diagnostic reads at most the visible channel/chat title and a peer identifier when exposed by the page. It does not read message bubbles, message history, private conversations, composer text, cookies, passwords, tokens, or Firefox profile databases.
- The UI distinguishes a failed Firefox bridge, an Eitaa login requirement, an open chat without verified channel type, and a possible channel page.

## Not yet verified or implemented

- Eitaa's live authenticated DOM selectors have not been validated against the owner's account. The channel marker is a best-effort compatibility selector and may not match future Eitaa Web releases.
- The current diagnostic does not enumerate channels, inspect channel posts, read analytics, or verify ownership/admin permissions.
- Automatic post publishing, scheduled publication, editing/deleting posts, and media upload are not enabled.
- No authenticated live-account test is claimed by GitHub CI. CI tests protocol behavior, origin guards, DOM diagnostic shape, and application startup only.
- Opening Firefox is not itself proof of an authenticated Eitaa session. The UI reports each layer separately.

## Safe next implementation gates

1. Confirm the exact channel-header and channel-type selectors against a live authorized Eitaa Web session without collecting message content.
2. Add a read-only channel metadata adapter and channel identity confirmation bound to the exact channel ID/title.
3. Add read-only post listing and analytics only after selector validation and owner confirmation.
4. Build local draft/media preparation and an editorial calendar independently of external publishing.
5. Implement publishing only after an explicit approval record binds exact channel ID, post text, media SHA-256 hashes, and scheduled time; then add a visible final confirmation and an idempotency guard.

No private messaging, login automation, private API, cookie/token scraping, or unapproved outbound action is permitted.


## Public channel read-only path — v0.3.37

An optional read-only reader now fetches the public page `https://eitaa.com/{username}` for a username saved in the channel profile. It parses only public post cards, visible post text, post ID/date, view counts, and same-origin photo URLs. It does not authenticate, use cookies, read private chats, or make any changes to the channel.

Limitations:
- Public channels only; private channels cannot be read by this path.
- Reads up to five public HTML pages by default using the page's `before` cursor, deduplicates post IDs, and stops on an empty/repeated page. The UI reports the page count and warns when the configured page cap is reached; this is still not an unlimited full-history archive.
- The parser depends on Eitaa's public HTML markup and is unofficial. If the markup changes, it may stop recognizing posts.
- View counts are whatever the public page exposes; missing counts remain unknown, not zero.
- This is separate from the Firefox Marionette connection to `web.eitaa.com`; opening the authenticated web app is not required for public-page reading.
- No publishing, editing, deleting, media upload, or private messaging is enabled.
