# Eitaa connection and publishing boundaries — v0.3.70 candidate

## Product scope

Vitrin is a channel-content assistant. It does not read private inboxes, send personal replies, or manage customer/project workflows. Legacy local tables do not authorize exposing those workflows in the active UI.

Two independent paths must not be conflated:

1. **Eitaa Web in Firefox** — owner-operated browser access and limited diagnostics/public-page context. Vitrin does not automate login or inspect cookies, passwords, tokens, or private browser storage.
2. **EitaaYar Bot API** — separate outbound channel delivery. It is not the Eitaa Web browser session.

## Eitaa Web and public research

- Vitrin launches installed Firefox with the owner-selected registered profile and local Marionette bridge. The default existing Firefox profile is selected when unambiguous.
- The owner signs in manually on the official Eitaa Web page.
- Diagnostics are presence/metadata-only; they must not read message bubbles, private history, composer contents, cookies, passwords, tokens, or Firefox profile databases.
- The public HTML reader can retrieve public channel posts only. It validates the `eitaa.com` origin, restricts redirects, bounds response size/time and pagination, verifies each post card belongs to the requested username, deduplicates post IDs, and reports coverage limits.
- Generic external-page navigation in Firefox is disabled. Public market research uses only a fixed DuckDuckGo HTML endpoint over a DNS-pinned HTTPS connection, rejects private/reserved DNS answers and redirects, and parses bounded static HTML. Search-result destinations, scripts, and subresources are not loaded in Firefox.

## EitaaYar API and destination boundary

Official provider PDF: https://eitaayar.ir/assets/download/API_eitaayar.ir.pdf

The provider PDF documents `getMe`, `sendMessage`, and an upload method described in the detailed `sendFile` section. Its method index calls the upload method `sendDocument`, while the detailed section says `sendFile`; Vitrin uses the detailed `sendFile` method and never tries an alternate method after a failure.

The PDF says `chat_id` identifies a group or channel registered in the EitaaYar panel's channels section and allows a username without `@`. This is not a programmatic guarantee that every username resolves to a channel rather than a group. The response example includes `chat.type=public`, but that response exists only after a send and cannot serve as a no-send preflight.

Vitrin therefore combines three independent controls:

1. A no-send diagnostic calls only `getMe` and reads one page from the public Eitaa reader. The exact public username must match and at least one public post must be present. This does not prove API destination type or bot admin permission.
2. The owner must explicitly attest in settings that the exact destination is registered in the EitaaYar panel's channel list, is the intended public Vitrin channel (not a group or personal account), and the bot is permitted to publish there. This attestation is bound to the normalized username, settings generation and SHA-256 fingerprint of the exact DPAPI-protected token. Editing the username or token clears the checkbox and invalidates the previous attestation.
3. Before any send, the content library requires a current diagnostic result and current owner attestation. The final approval window displays the exact destination, full text and attachment name/size/SHA-256. Only the owner's explicit final approval can start a send. The send response must return `chat.type=public` and the exact same username; otherwise the result is ambiguous and no retry is attempted.

Additional constraints:

- Only a public username is accepted; numeric chat IDs are rejected.
- The configured destination must exactly match the public username in the saved channel profile.
- The token is stored locally using Windows DPAPI and is never logged or placed in the repository.
- Immediate publication is a one-shot operation. SQLite uses an atomic approval transition and a durable unique send claim across processes before network I/O.
- Text is limited to 4,000 characters. One media file per post is supported; captions are limited to 1,000 characters and uploads to 20 MB.
- The file bytes are rechecked against the approved SHA-256 immediately before upload. Redirects are rejected. Network failures are never retried because the remote outcome may be ambiguous.
- A successful API response is not independent proof of public visibility. The owner must inspect the intended public channel after a real authorized test.
- Scheduled outbound publication remains disabled in v0.3.70. The local calendar is for editorial planning only.

## Approval and local content calendar

- A draft must pass the automatic claim/evidence review or the seven-point manual QA checklist.
- The approval window revalidates the unique matching draft, claim review, destination, exact text and media hashes.
- A pending approval cannot be approved if the current token, destination diagnostics or owner attestation have changed.
- The owner’s Approve button is the single final decision; there is no duplicate confirmation dialog.
- The SQLite compare-and-swap approval transition and unique publication claim prevent duplicate approvals or sends across separate application/database connections.
- If the process stops after the send claim or the response is lost, the outcome remains ambiguous and the approval is never automatically retried.
- The local content calendar stores editorial plans and draft metadata only; scheduled outbound delivery is disabled.

## Active-scope isolation

The active mission list contains only `channel_management`, `channel_content`, `marketing`, and `market_research`. Legacy project, private-message, sales, customer-operation and other out-of-scope records remain stored for data preservation, but are hidden from the active list and rejected by Groq execution and ChatGPT Web dispatch. Automatic continuation after a web-AI response selects only supported channel missions.

## Not verified / not supported

- Live authenticated ChatGPT Web behavior, current DOM selectors and the owner's actual Firefox session remain unverified in CI.
- Live EitaaYar delivery, owner bot permissions, provider account status, quotas and actual public post visibility must be checked on the owner's account after the candidate passes all engineering gates.
- The official API response must match the configured public username and `chat.type=public`; this still does not replace the owner's post-send inspection.
- Eitaa Web's authenticated channel selectors have not been accepted against the owner's live session.
- Private-channel reading, full archive retrieval, multi-file albums, editing/deleting posts, private inbox reading, personal replies, direct messages and scheduled outbound delivery are not supported in this candidate.
- GitHub CI and Windows startup smoke tests do not replace owner-account/live-network acceptance.

## Future owner acceptance sequence

1. Enter the EitaaYar token only in Vitrin's local settings; never share it in chat, GitHub, screenshots, logs or documents.
2. Enter the exact public channel username that is also registered in the EitaaYar panel's channels list.
3. Tick the owner attestation only after personally confirming that this exact destination is the intended public channel and that the bot has permission to publish.
4. Run the no-send diagnostic and confirm getMe plus the public Eitaa page both match.
5. Create a harmless test draft, complete QA, and review the exact target and full payload.
6. Approve one harmless test post. Inspect the public channel manually and compare it with the approved payload.
7. Never retry an ambiguous send; inspect the channel manually first.
8. Do not expect scheduled publication in v0.3.70.

Never share passwords, verification codes, API keys, bot tokens, private messages or screenshots containing secrets.
