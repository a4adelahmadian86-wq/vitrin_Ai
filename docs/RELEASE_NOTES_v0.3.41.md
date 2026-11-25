# Vitrin AI v0.3.41 — EitaaYar publishing and AI model settings

## Added
- EitaaYar API client using the documented HTTPS endpoint structure and form encoding.
- Non-invasive API connection test through `getMe`.
- EitaaYar token encryption for the current Windows user with DPAPI.
- Channel destination setting and QA-gated, owner-approved text publishing to the configured channel.
- Exact approval payload verification immediately before sending.
- No automatic retry after a timeout or ambiguous API response.
- Configurable Groq model ID, persisted locally; the existing API key DPAPI storage and privacy consent gates remain.

## Safety and known limits
- The documented EitaaYar API lists `getMe`, `sendMessage`, and file sending (`sendDocument` in the method list, described as `sendFile`); this release enables text publishing only.
- The documented API does not expose a pre-send `getChat` verification method. The channel ID/username must be copied from the EitaaYar panel and confirmed by the owner before approval.
- The API response is checked for a message ID and, when present, a matching returned channel username. A successful API response is not a substitute for manually confirming the post is visible.
- A network timeout is treated as ambiguous; Vitrin never resends automatically.
- Media attachments, automated schedule dispatch, analytics from authenticated channel history, and private-channel reading are not enabled by this release.
- Groq model IDs are configurable, but availability depends on the user's Groq account and current model catalogue. No paid fallback is configured.
- Existing public-channel analytics, content library, revision history, QA, calendar, channel profile, public post inspiration, Firefox bridge, and manual ChatGPT Web path are retained.
