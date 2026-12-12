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

## EitaaYar API — documented capability boundary

Official provider PDF: `https://eitaayar.ir/assets/download/API_eitaayar.ir.pdf`

The method index documents `getMe`, `sendMessage`, and `sendDocument`; the detailed upload section is titled `sendFile`. It does **not** document `getChat`, `getChatMember`, a channel-inspection method, or any other no-send method returning the resolved destination's channel type. The PDF mentions a provider-side `/testApi` page but does not specify it as a machine-callable no-send channel-type preflight. Vitrin must not invent a method from Telegram compatibility or third-party SDKs.

- `getMe` identifies the bot; it does not identify the destination.
- A public Eitaa page proves that a public page exists, not that EitaaYar resolves the API destination to that same channel.
- A successful send response identifies the destination only after a message has already been sent; it is too late for a pre-send safety check.
- Numeric destinations are rejected locally; that alone does not prove an API username resolves to a public channel.
- The token is stored locally using Windows DPAPI. It must never be committed, logged, pasted into chat, or included in a report.
- Redirects are rejected, response sizes/timeouts are bounded, and network failures are never retried automatically because the remote outcome may be ambiguous.

**Current v0.3.70 policy: all outbound EitaaYar text/file sends are disabled at both the desktop approval boundary and the public client methods.** The client does not call undocumented `getChat`; it fails before any send request or upload. New scheduled publication is disabled in the UI, and previously stored schedules are failed before token access or network I/O. No EitaaYar message or file is sent.

This restriction can be reconsidered only after the provider publishes and confirms a documented no-send method returning the exact resolved username and public-channel type, and that method is tested against a real owner-authorized bot/channel without sending content.

## Approval and local content calendar

- Drafts remain local until the owner reviews them.
- Content QA, exact draft fingerprinting, source/evidence records, and media hash checks remain active.
- The local content calendar stores editorial plans and draft metadata only.
- Calendar entries are not permission to publish. The scheduled dispatcher must not send while EitaaYar publication is disabled.
- A future provider-approved path must preserve the exact reviewed text, destination, attachment hashes, one-shot send claim, and ambiguous-outcome handling before re-enable.

## Active-scope isolation

The active mission list contains only `channel_management`, `channel_content`, `marketing`, and `market_research`. Legacy project, private-message, sales, customer-operation and other out-of-scope records remain stored for data preservation, but are hidden from the active list and rejected by Groq execution and ChatGPT Web dispatch. Automatic continuation after a web-AI response selects only supported channel missions.

## Not verified / not supported

- Live authenticated EitaaYar delivery is intentionally disabled and has not been tested.
- The owner's channel permissions, provider account status, quotas, and public post delivery cannot be inferred from `getMe`.
- Eitaa Web's authenticated channel selectors have not been accepted against the owner's live session.
- Private-channel reading, full archive retrieval, multi-file albums, editing/deleting posts, private inbox reading, personal replies, and direct messages are not supported in the active product.
- GitHub CI and Windows startup smoke tests do not replace owner-account/live-network acceptance.

## Re-enable acceptance gates

1. Confirm the provider's current official PDF includes the no-send channel-type method and exact response schema.
2. Test it with the owner's real token and exact configured public-channel username. It must return the same username and public-channel type without sending content.
3. Confirm bot admin permission separately in the provider panel.
4. Only then enable a harmless owner-approved test draft, with the full payload and exact destination visible before final approval.
5. Inspect the resulting public post and compare it with the approved payload.
6. Never repeat a send whose outcome is ambiguous; inspect the channel manually first.
