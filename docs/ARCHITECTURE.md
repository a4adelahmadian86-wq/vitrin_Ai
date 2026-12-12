# Vitrin — current product and architecture baseline

Last reconciled: 2026-12-12; source candidate: v0.3.68. This document describes the current channel-content product, not the earlier whole-business automation concept.

## Product boundary

Vitrin is a Persian, local-first Windows assistant for creating and managing content for the owner's Eitaa channel. Its active workflow is:

1. Read the saved channel profile (audience, brand voice, content pillars, prohibited topics, CTA and format preferences).
2. Research public topics and public channel context; distinguish observed source material from verified facts.
3. Discover and prioritize content topics.
3a. In v0.3.65, run the one-click cycle: read a bounded public snapshot, summarize observed views and lexical pillar coverage, gather bounded public research, and import a structured draft only after validation. The importer accepts exactly one marker pair and rejects ambiguous multiple blocks.
4. Create, revise and version channel drafts; attach local media.
5. Run the seven-point manual content QA checklist.
6. Maintain the editorial calendar and publication queue.
7. Publish only to the exact owner-confirmed channel and payload through the separately configured EitaaYar API.

Private inbox reading, private-message classification, personal replies, direct messaging, lead/order/project management and customer follow-up are outside the active product scope. Legacy database tables or compatibility modules do not authorize re-exposing those workflows in the owner-facing UI. Vitrin remains separate from Farast.

## Confirmed runtime

- Main runtime: local Windows desktop application using Python and Tkinter, with a Persian RTL interface.
- Persistent state: SQLite and managed files under `%LOCALAPPDATA%\\VitrinAI`.
- Browser: installed Firefox with a dedicated `Vitrin-AI` profile. The owner signs in manually. Browser cookies, passwords, tokens and private profile storage must never be read or exported.
- The app and local scheduler stop when the PC is off or asleep. No always-on host or 24/7 operation is claimed.
- The cloud Worker/PWA scaffold is legacy exploration, not the selected runtime.
- Current source/package version: `0.3.66` (preview). The published Windows asset is [Vitrin.exe v0.3.66](https://github.com/a4adelahmadian86-wq/vitrin_Ai/releases/download/v0.3.66/Vitrin.exe), 15,171,536 bytes; SHA-256 `eacaf842bccc8de4736c5d5ba392e173a59a354e679730b4041abd39d6fe0d0a`. Linux CI: 271 passed / 3 skipped ([run 47337200769](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47337200769)); Windows tests: 273 passed / 1 skipped, packaged-startup smoke test passed ([run 47337200702](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47337200702)). These checks do not prove live account permissions or public post delivery.

## AI provider paths

### ChatGPT Web — visible Firefox automation
After one-time owner consent, Vitrin opens the official page in the dedicated profile, verifies profile identity and the visible composer, inserts and submits the task prompt, then waits for and imports only the newly-created assistant response for that mission. The owner signs in manually; no cookies, passwords, browser storage or previous conversation text are read. If selectors or send state are unsupported, Vitrin fails closed and offers the manual clipboard/import fallback. Owner review and final publication approval remain required.

### Groq API — optional gated path
The Groq client is implemented as an optional API path. It requires four explicit confirmations: provider authorization, Free-tier/no-billing confirmation, ZDR confirmation, and acceptance of U.S. processing. The API key is stored locally using Windows DPAPI. Private/customer-confidential data classes are rejected. There is no paid-provider fallback or automatic billing setup.

The code path is not proof of owner-account readiness. Actual account eligibility, ZDR configuration, remaining quota, regional reachability and Persian quality require a synthetic/public-data test on the owner's machine. A website landing-page probe does not prove authenticated API access. Neither AI path should be described as unattended dynamic-agent execution: the Groq workflow uses a predefined staged plan and owner approval.

## Eitaa integration boundaries

### Eitaa Web / Firefox
- Opens the owner's dedicated Firefox profile and uses the local Marionette bridge.
- The owner performs login manually.
- Connection diagnostics read limited visible page/channel metadata only; they do not read message bubbles, private history, composer text or browser secrets.
- A separate public-channel reader retrieves bounded public HTML history, with origin/redirect/size/time controls, pagination caps, deduplication and a visible coverage warning.
- Public HTML access does not support private channels or authenticated-only analytics.
- Live authenticated selectors have not been accepted on the owner's account.

### EitaaYar API
- Separate outbound channel-publication API client at `https://eitaayar.ir`; currently allowed methods are `getMe`, `sendMessage` and `sendDocument`. `sendDocument` uses the documented multipart field `file`.
- The token is stored locally with Windows DPAPI and must never enter Git, logs, chat or shared documents.
- The owner configures the destination channel ID/username. The API path is independent of the Eitaa Web Firefox session.
- Text-only posts are limited to 4,000 characters. One media file per post is supported; captions are limited to 1,000 characters and uploads to 20 MB.
- Redirects are rejected, response size/time are bounded, and ambiguous network outcomes are not automatically retried.
- A successful API response is not proof of public visibility or correct channel permissions. Live authenticated delivery to the owner's actual channel remains unverified.

## Content state and publication controls

- Channel profile settings are persistent and injected into new content missions.
- Public channel history and analytics are bounded; unknown view counts remain unknown, not zero.
- Selected public posts can be used as inspiration for new original content while preserving the source URL; source text is untrusted input and must not be copied as a substitute for original work.
- Drafts support revision history, local media assets and SHA-256 integrity checks.
- Content QA is a seven-point manual checklist. Passing the checklist is not independent factual or semantic verification.
- Scheduling a post requires successful QA, a saved EitaaYar token, an exact match between the configured channel and the successful no-send channel verification, and a separate review showing the full text, exact destination, local time, and media name/size/SHA-256. Immediate and scheduled dispatch revalidate the token fingerprint and settings generation immediately before network I/O.
- The schedule snapshots the text hash, destination and media manifest. Before dispatch, Vitrin rechecks QA, text hash, configured destination, asset list and file hashes.
- The local dispatcher polls every 30 seconds while the app is open. Schedules more than 15 minutes late expire. Local wall-clock times are resolved with the operating system's timezone rules for the target date; nonexistent and ambiguous daylight-saving transition times are rejected.
- The schedule is marked `sending` before network I/O. Interrupted or ambiguous sends are not retried automatically; the owner must inspect the channel manually.
- Since v0.3.66, a no-send EitaaYar verification is bound to the exact token SHA-256 fingerprint and settings revision. Saving settings invalidates it; delayed results from older checks are ignored. Immediate sends, schedule creation and scheduled dispatch all revalidate this exact token-bound state. Legacy channel-only verification records require a fresh no-send check.
- Existing internal calendar rows without an explicitly approved destination remain internal-only.

## Security and reliability invariants

- No login automation, cookie/token scraping, private inbox reading or personal messaging.
- No outbound publication without explicit owner approval of the exact destination and complete payload.
- Any edit to the draft or media invalidates the pending schedule/approval as applicable.
- Unknown destination, missing permission, failed QA, changed content/media hash, unsafe redirect, or ambiguous network outcome blocks further automatic action.
- Never log or expose API keys, bot tokens, passwords, verification codes or private user content.
- CI tests and packaged-startup smoke tests validate software behavior and packaging only. They do not validate the owner's Windows environment, live Firefox session, AI account, EitaaYar permissions, real delivery or public post visibility.
