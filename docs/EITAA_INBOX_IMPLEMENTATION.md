# Eitaa connection and publication boundaries — v0.3.70 candidate

## Product scope

Vitrin is a channel-content assistant. It does not read private inboxes, send personal replies, or manage customer/project workflows. Legacy local tables and helper code are retained for data compatibility but do not authorize exposing those workflows in the active UI.

Two independent paths must not be conflated:

1. **Eitaa Web in Firefox** — owner-operated browser access and limited diagnostics/public-page context. Vitrin does not automate login or inspect cookies, passwords, tokens, or private browser storage.
2. **EitaaYar Bot API** — separate connection diagnostics. In v0.3.70 it is diagnostic-only; outbound text and file publication are disabled.

## Eitaa Web and public research

- Vitrin launches installed Firefox with the owner-selected registered profile and local Marionette bridge. The default existing Firefox profile is selected when unambiguous.
- The owner signs in manually on the official Eitaa Web page.
- Diagnostics are presence/metadata-only; they must not read message bubbles, private history, composer contents, cookies, passwords, tokens, or Firefox profile databases.
- The public HTML reader can retrieve public channel posts only. It validates the `eitaa.com` origin, restricts redirects, bounds response size/time and pagination, verifies each post card belongs to the requested username, deduplicates post IDs, and reports coverage limits.
- Generic external-page navigation in Firefox is disabled. Public market research uses only a fixed DuckDuckGo HTML endpoint over a DNS-pinned HTTPS connection, rejects private/reserved DNS answers and redirects, and parses bounded static HTML. Search-result destinations, scripts, and subresources are not loaded in Firefox.
- Search snippets are unverified leads, not source-page evidence. The current research prompt explicitly forbids factual claims based only on snippets.

## EitaaYar API: diagnostic-only state

Official provider PDF: https://eitaayar.ir/assets/download/API_eitaayar.ir.pdf

The provider PDF's method index lists `getMe`, `sendMessage` and `sendDocument`; its detailed upload section is titled `sendFile`. It documents `chat_id` as a group/channel identifier registered in the panel and permits a username without `@`. It does not document a no-send `getChat`/destination-inspection method or an explicit guarantee that a username destination is public-channel-only. The response example exposes `chat.type` only after a send.

Therefore v0.3.70 deliberately uses EitaaYar only for diagnostics:

- The lowest-level API allowlist permits only `getMe`.
- The public Eitaa page is read separately to check that the configured username is a public page with posts.
- These checks do not prove API destination type or bot admin permission and do not authorize publication.
- The settings UI labels the integration diagnostic-only. The owner-attestation checkbox is disabled; saving settings clears legacy attestation/authorization markers.
- The approval window's EitaaYar publication button is disabled. Direct approval attempts are rejected before the approval state changes.
- The direct publication entry point returns before reading approvals, claiming a send, loading a token for delivery, creating a worker, or performing network I/O.
- Scheduled outbound publication is disabled. Historical due schedules are stopped locally before token access/network I/O.
- No text, file, private message, or test message is sent to EitaaYar in this candidate.

The code retains draft hashes, media checks, atomic approval transitions and one-shot claim infrastructure for a future transport only after a documented no-send destination-type preflight or another enforceable channel-only mechanism exists. The presence of these safeguards does not mean sending is enabled.

## Local content calendar and media

- The local calendar stores editorial plans and draft metadata only; it does not dispatch outbound messages.
- The content library stores media locally with SHA-256 metadata. Hashes are checked for local preview and draft QA; no media is uploaded to EitaaYar in v0.3.70.
- The approval window may display draft text, destination metadata and attachment hashes for review, but its EitaaYar approval action remains disabled.

## Active-scope isolation

The active mission list contains only `channel_management`, `channel_content`, `marketing`, and `market_research`. Legacy project, private-message, sales, customer-operation and other out-of-scope records remain stored for data preservation, but are hidden from the active list and rejected by Groq execution and ChatGPT Web dispatch. Automatic continuation after a web-AI response selects only supported channel missions.

## Current engineering verification and remaining blockers

- The Linux and Windows automated suites and the packaged startup smoke are tracked in the draft PR; they do not prove live ChatGPT Web DOM compatibility or visual responsiveness on the owner's machine.
- Live authenticated ChatGPT Web behavior, current DOM selectors and the owner's actual Firefox session remain unverified in CI.
- Live EitaaYar delivery is intentionally not attempted in v0.3.70.
- The official API PDF does not provide a no-send destination-type preflight. This is tracked as issue #146 and blocks any re-enablement of outbound delivery.
- Private-channel reading, full archive retrieval, multi-file albums, editing/deleting posts, private inbox reading, personal replies, direct messages and scheduled outbound delivery are not supported.

## Future release gates before publication can be reconsidered

1. Obtain authoritative provider documentation or a transport contract that proves the exact API destination is the intended public channel without sending any message or file.
2. Implement the proof as a fail-closed preflight bound to the exact token fingerprint and channel identifier.
3. Add regression tests proving every alternate call path, including legacy approvals and scheduled records, remains blocked when the preflight is absent, stale or mismatched.
4. Pass Linux and Windows full suites, package the EXE, and complete exact call-site/security review.
5. Only then plan an owner-controlled live acceptance with a harmless test post and manual inspection of the public channel.

Until those gates are met, do not attempt a live post and do not treat owner attestation, `getMe`, or a public webpage as publication authorization.

Never share passwords, verification codes, API keys, bot tokens, private messages or screenshots containing secrets.
