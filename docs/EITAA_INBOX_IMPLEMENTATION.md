# Eitaa connection and publishing boundaries — v0.3.70 candidate

## Product scope

Vitrin is a channel-content assistant. It does not read private inboxes, send personal replies, or manage customer/project workflows. Legacy local tables do not authorize exposing those workflows in the active UI.

Two independent paths must not be conflated:

1. **Eitaa Web in Firefox** — owner-operated browser access and limited diagnostics/public-page context. Vitrin does not automate login or inspect cookies, passwords, tokens, or private browser storage.
2. **EitaaYar Bot API** — a separate outbound integration. It is not the Eitaa Web browser session and does not prove that the bot has channel-admin permission.

## Eitaa Web

- Vitrin launches installed Firefox with the owner-selected registered profile and local Marionette bridge.
- The owner signs in manually on the official Eitaa Web page.
- Diagnostics are presence/metadata-only; they must not read message bubbles, private history, composer contents, cookies, passwords, tokens, or Firefox profile databases.
- The public HTML reader can retrieve public channel posts only. It validates the `eitaa.com` origin, restricts redirects, bounds response size/time and pagination, verifies each post card belongs to the requested username, deduplicates post IDs, and reports coverage limits.
- Generic external-page navigation in Firefox is disabled. Public market research uses only a fixed DuckDuckGo HTML endpoint over a DNS-pinned HTTPS connection, rejects private/reserved DNS answers and redirects, and parses bounded static HTML. Search-result destinations, scripts, and subresources are not loaded in Firefox.

## EitaaYar API — documented username-based channel delivery

Official provider PDF: `https://eitaayar.ir/assets/download/API_eitaayar.ir.pdf`

The PDF documents `getMe`, `sendMessage`, and the upload method described in the `sendFile` section (the method index also labels it `sendDocument`). In the `sendMessage` parameters it explicitly states that `chat_id` may be the channel username without `@`, instead of the channel identifier. Vitrin therefore does not call undocumented `getChat`.

The no-send verification sequence is:

1. Call documented `getMe` to identify the configured bot.
2. Fetch the public Eitaa page for the exact configured username and require that the page reader returns the same username and public posts.
3. Save a verification marker bound to the exact channel username, current settings revision, and SHA-256 fingerprint of the DPAPI-protected token.
4. Before a final owner approval can be accepted, re-check that the token, destination, and verification marker are still current.
5. Immediately before each send, re-fetch the public page and require the same username. The documented API receives that exact username without `@` as `chat_id`.
6. After sending, require the API response to identify the same username and public channel type. If the response is missing, mismatched, or ambiguous, do not retry automatically; the owner must inspect the channel manually.

This proves that the configured API destination string is the same public channel username shown by Eitaa Web, using the provider-documented `chat_id` form. It does **not** prove bot administrator permission. The owner must add/configure the bot for this exact channel in the EitaaYar panel and grant the required posting permission. If permission is absent, the API may reject the send; the result is recorded and never retried automatically.

- The token is stored locally using Windows DPAPI. It must never be committed, logged, pasted into chat, or included in a report.
- Redirects are rejected, response sizes/timeouts are bounded, and network failures are never retried automatically because the remote outcome may be ambiguous.
- The API's `sendFile` detailed section is used for uploads; the PDF method index also says `sendDocument`. The UI discloses this documentation naming inconsistency before media approval.

**Current v0.3.70 policy: immediate text and single-file publication is enabled only after the current getMe/public-page verification, exact payload/hash checks, and the owner's final approval.** The app does not use `getChat`. Scheduled publication remains disabled so no post can be sent without a contemporaneous owner approval. No test message is sent during connection checks.

## Approval and local content calendar

- Drafts remain local until the owner reviews them.
- Content QA, exact draft fingerprinting, source/evidence records, and media hash checks remain active.
- The local content calendar stores editorial plans and draft metadata only.
- Calendar entries are not permission to publish. The scheduled dispatcher remains disabled; each outbound post requires a contemporaneous owner approval.
- A future provider-approved path must preserve the exact reviewed text, destination, attachment hashes, one-shot send claim, and ambiguous-outcome handling before re-enable.

## Active-scope isolation

The active mission list contains only `channel_management`, `channel_content`, `marketing`, and `market_research`. Legacy project, private-message, sales, customer-operation and other out-of-scope records remain stored for data preservation, but are hidden from the active list and rejected by Groq execution and ChatGPT Web dispatch. Automatic continuation after a web-AI response selects only supported channel missions.

## Not verified / not supported

- Live authenticated EitaaYar delivery has not been tested on the owner's token/channel; the first real post requires owner approval and manual inspection of the resulting public post.
- The owner's channel permissions, provider account status, quotas, and public post delivery cannot be inferred from `getMe`.
- Eitaa Web's authenticated channel selectors have not been accepted against the owner's live session.
- Private-channel reading, full archive retrieval, multi-file albums, editing/deleting posts, private inbox reading, personal replies, and direct messages are not supported in the active product.
- GitHub CI and Windows startup smoke tests do not replace owner-account/live-network acceptance.

## Owner-side acceptance gates

1. Configure the bot in the EitaaYar panel for the exact public channel username and grant posting permission.
2. Run the no-send getMe/public-page check; confirm the displayed username matches the intended channel.
3. Review a harmless draft, exact destination, and media hash in the approval window.
4. Give final approval only after checking the exact text and attachment.
5. Inspect the resulting public post and compare it with the approved payload.
6. Never repeat a send whose outcome is ambiguous; inspect the channel manually first.
