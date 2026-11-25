# Vitrin AI v0.3.34 — Channel Connection Preview

## Fixed in this preview
- Put the Eitaa connection action directly on the main home screen.
- Launch Firefox with the dedicated Vitrin-AI profile and Marionette enabled.
- Verify the actual local Firefox Marionette handshake and WebDriver session instead of treating a browser launch as a connection.
- Add bounded retry/status feedback while Firefox starts.
- Add an Eitaa channel-page diagnostic that checks official origin, login state, app shell, visible channel/chat header metadata, and composer presence.
- Diagnostic reads only page chrome and a possible channel title/ID; it does not read message bubbles, private inboxes, or composer text.
- Remove dormant private inbox reading and direct-message approval workflows from the active desktop UI.
- Remove the home-screen approval queue that could be used for direct messaging.
- Preserve old local data; no migration deletes historical records.

## Connection status levels
1. Firefox launch requested.
2. Marionette bridge and WebDriver session verified.
3. Eitaa login requirement or signed-in app shell detected.
4. A possible channel header detected; exact channel type still depends on Eitaa's live DOM markers.

## Not yet complete
- Live authenticated Eitaa selector validation is not available in CI.
- Channel enumeration, posts, analytics, media upload, scheduled publication, and automatic publishing are not yet enabled.
- Publishing remains disabled until exact channel identity, post text, media hashes, schedule, and final owner confirmation are bound together.
- ChatGPT Web remains a manual handoff; Groq remains gated by explicit consents and live benchmark.

