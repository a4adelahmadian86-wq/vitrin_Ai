# Eitaa connection and publishing boundaries — current source v0.3.66

## Product scope

Vitrin is a channel-content assistant. It does not read private inboxes, classify private customer messages, send personal replies, or manage customer/project workflows. Legacy local tables or compatibility code do not authorize exposing those workflows in the active UI.

Two independent Eitaa paths exist and must not be conflated:

1. **Eitaa Web in Firefox** — owner-operated browser access and limited diagnostics/public-page context. Vitrin does not automate login or inspect cookies, passwords, tokens, or private browser storage.
2. **EitaaYar API** — a separate outbound bot/API integration used for owner-approved channel publication. It is not the Eitaa Web browser session and does not prove that the owner has channel-admin permission.

## Eitaa Web connection

- Vitrin launches the installed Firefox executable with the dedicated `Vitrin-AI` profile and Marionette bridge.
- The owner signs in manually on the official Eitaa Web page.
- Diagnostics distinguish the Firefox bridge, login requirement, open chat, and possible channel page.
- Diagnostics are presence/metadata-only; they must not read message bubbles, private history, composer contents, cookies, passwords, tokens, or Firefox profile databases.
- A separate public HTML reader can retrieve public channel posts only. It validates the `eitaa.com` origin, restricts redirects, bounds response size/time and pagination, verifies each post card belongs to the requested channel username, deduplicates post IDs, and reports coverage limits.
- Public reader capabilities do not grant access to private channels or authenticated-only analytics.

## EitaaYar outbound API

- Client origin: `https://eitaayar.ir`; methods currently allowed by the client: `getMe`, `sendMessage`, and `sendFile`. The official API PDF's method index lists `sendDocument`, while its detailed upload section describes `sendFile`; this discrepancy remains unresolved until a live, owner-approved upload test. No alternate-method fallback is attempted.
- The token is stored locally using Windows DPAPI; it must never be committed, logged, pasted into chat, or included in a report.
- Saving connection settings advances the verification generation and clears the previous verification record. The no-send connection test calls `getMe` and reads one page from the public Eitaa channel reader; a successful result is bound to the SHA-256 fingerprint of the exact DPAPI-protected token, the configured public-channel username and the settings generation that was tested.
- Delayed verification results from an older generation are ignored. Both immediate publication and scheduled dispatch revalidate the token fingerprint, settings generation and exact configured username immediately before network I/O; a legacy channel-only marker is insufficient. The API response must identify the same username and `chat.type=public`; otherwise the result is treated as ambiguous and is never retried.
- Destination must be a public channel username (with or without `@`); numeric chat IDs are rejected to prevent routing a post to a personal user ID.
- Text-only publication is limited to 4,000 characters. One media file per post is supported; media captions are limited to 1,000 characters and uploads to 20 MB. The client now also passes the documented optional `date` Unix timestamp, `title`, and `disable_notification` fields for media requests; server-side scheduled media delivery is not enabled until confirmed with the provider.
- The client rejects redirects, bounds response size/time, and does not automatically retry network failures because the remote outcome may be ambiguous.
- A successful API response is not independent proof of public visibility. The owner must inspect the intended channel after a real authorized test.

## Approval and scheduled publication — v0.3.66

- A draft must pass all seven manual content-QA checks.
- For immediate publication, the review window displays the complete message, exact destination and attachment hashes; the owner's explicit Approve or Reject button is the single final decision, without a second duplicate confirmation.
- Immediate EitaaYar network delivery runs in a background worker. The durable `eitaayar.send_started` event is committed before network I/O; an ambiguous outcome is never retried, and the UI remains responsive.
- Before a schedule can be created, the saved EitaaYar token must exist, the configured public-channel username must match the requested destination, and the no-send `getMe` plus public-channel check must have succeeded for that same channel.
- Before enabling scheduled publication, the owner sees the full text, exact destination, local schedule time, and media name/size/SHA-256 in a separate review window.
- The schedule stores the approved text hash, destination and media manifest. Before dispatch, Vitrin rechecks QA state, text hash, configured destination, asset list and file hashes.
- The dispatcher checks due schedules every 30 seconds while the desktop app is running.
- Local wall-clock times are resolved with the operating system's timezone rules for the target date. Nonexistent spring-forward times and ambiguous fall-back times are rejected before the schedule is saved.
- Vitrin must remain open and online at the scheduled time. A schedule more than 15 minutes late expires.
- The schedule is marked as sending before network I/O. If the app stops during a send or the response is lost, the outcome is marked ambiguous and is never retried automatically.
- Existing calendar rows without an explicitly confirmed EitaaYar destination remain internal-only.
- The app records the API result; the owner should still verify the public post in Eitaa. Direct messages to personal user accounts are not an allowed destination.
- The channel-connection card distinguishes an absent token, saved destination, successful no-send identity/public-page check, and the remaining unverified admin permission. The settings view displays the bot identity returned by `getMe`.
- If no EitaaYar destination has been saved, the settings field is prefilled from the owner-approved public channel username in the channel profile. An explicitly saved destination takes precedence; this prefill never marks the destination verified or enables sending.
- When EitaaYar returns a media caption, the adapter compares it with the exact approved caption. A mismatch is treated as ambiguous and is never automatically retried.

## Active-scope isolation

- The active mission list contains only `channel_management`, `channel_content`, `marketing`, and `market_research`.
- Legacy project, private-message, sales, customer-operation and other out-of-scope records remain stored for data preservation, but are hidden from the active list and rejected by both Groq execution and ChatGPT Web dispatch.
- Automatic continuation after a web-AI response selects only supported channel missions.

## Not verified / not supported

- Live authenticated EitaaYar delivery using the owner's real token and destination has not been independently verified in this development environment.
- The owner's channel permissions, provider account status, quotas, and actual public post visibility remain to be checked on the owner's account.
- Eitaa Web's authenticated channel selectors have not been accepted against the owner's live session.
- Private-channel reading, full archive retrieval, multi-file albums, editing/deleting published posts, private inbox reading, personal replies, and direct messages are not supported in the active product.
- GitHub CI tests and Windows startup smoke tests do not replace owner-account/live-network acceptance.

## Safe acceptance sequence

1. Confirm the downloaded EXE is the intended version and launch it on the owner's Windows machine.
2. Enter the EitaaYar token and the public channel username only in Vitrin's local settings; run the no-send connection test and confirm both `getMe` and the public-channel page check succeed.
3. Confirm the exact channel destination in the provider panel and verify that the bot is permitted to publish there.
4. Use a harmless, owner-approved test draft; pass QA and review the exact destination and complete payload.
5. Publish one test post only after explicit owner confirmation; inspect the resulting public post and compare its text/media with the approved payload.
6. Test scheduled dispatch only with a future test time while the app and network remain available.
7. Never repeat a send whose outcome is ambiguous. Check the channel manually before deciding what to do next.
