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

## EitaaYar API — diagnostic only; outbound delivery disabled

Official provider PDF: `https://eitaayar.ir/assets/download/API_eitaayar.ir.pdf`

The PDF documents `getMe`, `sendMessage`, and the upload method described in the `sendFile` section. It allows a channel username without `@` as `chat_id`, but this does not prove that the API resolves every such username exclusively to a public channel. The response's `chat.type` is available only after a send has already been attempted; checking it afterward cannot prevent a message from reaching an unintended destination.

No documented no-send `getChat` or equivalent destination-inspection method is available in the provider PDF. The provider website's `/testApi` page is not a documented Bot API method with a defined channel-type result. Vitrin must not invent or call an undocumented method.

**Current v0.3.70 policy: all outbound EitaaYar text and file methods fail closed before network I/O.** This is enforced in both public methods and their internal transport helpers, not only in the desktop UI. The owner-approval button is disabled, the desktop approval handler rejects any direct approval attempt, and old scheduled records are failed locally before token access or network I/O. No test post, text, or file is sent.

The connection check may still call documented `getMe` and inspect the public Eitaa page as diagnostics. It does not mark publication as authorized and does not prove bot administrator permission or API destination type. The token remains protected with Windows DPAPI. No private-message or customer-project functionality is enabled.

A future release may re-enable publication only after an authoritative, documented, no-send API guarantee or another enforceable channel-only transport is available, together with regression tests showing that every send route is restricted to public channels before network I/O.

## Approval and local content calendar

- Drafts remain local until the owner reviews them.
- Content QA, exact draft fingerprinting, source/evidence records, and media hash checks remain active.
- The local content calendar stores editorial plans and draft metadata only.
- Calendar entries are editorial metadata only. Both immediate and scheduled outbound delivery are disabled; no owner approval can trigger a network send in this version.
- A future provider-approved path must preserve the exact reviewed text, destination, attachment hashes, one-shot send claim, and ambiguous-outcome handling before re-enable.

## Active-scope isolation

The active mission list contains only `channel_management`, `channel_content`, `marketing`, and `market_research`. Legacy project, private-message, sales, customer-operation and other out-of-scope records remain stored for data preservation, but are hidden from the active list and rejected by Groq execution and ChatGPT Web dispatch. Automatic continuation after a web-AI response selects only supported channel missions.

## Not verified / not supported

- Live authenticated EitaaYar delivery is not available in v0.3.70; all text/file sends and approval-triggered delivery are blocked before network I/O.
- A future release must first provide an authoritative documented no-send destination-type check or a separately enforceable channel-only transport. Only after that implementation passes CI can a controlled owner-approved live delivery acceptance be planned.
- The owner's channel permissions, provider account status, quotas, and public post delivery cannot be inferred from `getMe`.
- Eitaa Web's authenticated channel selectors have not been accepted against the owner's live session.
- Private-channel reading, full archive retrieval, multi-file albums, editing/deleting posts, private inbox reading, personal replies, and direct messages are not supported in the active product.
- GitHub CI and Windows startup smoke tests do not replace owner-account/live-network acceptance.

## Current owner-side diagnostic checks (no publication)

1. If desired, enter the EitaaYar token locally in Vitrin; never share it in chat, GitHub, screenshots, or documents.
2. Run the diagnostic getMe/public-page check and confirm that the bot username and public page are displayed as diagnostics only.
3. Confirm the UI states that outbound text, file and scheduled publication are disabled.
4. Confirm no approval action, scheduled item or legacy send method can start a network request.
5. Do not attempt a live post in this candidate. This is an engineering preview, not yet ready for owner acceptance.
