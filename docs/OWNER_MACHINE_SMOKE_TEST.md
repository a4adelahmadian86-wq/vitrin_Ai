# Owner-machine acceptance test — current channel-content product

Last reconciled: 2026-12-12.

## Important version gate

- Latest published Preview: `v0.3.69`. It is not owner-accepted.
- Next engineering candidate: `v0.3.70` on branch `fix/channel-safety-and-atomic-publication-v0369`. **Do not begin owner-machine acceptance yet.** Linux and Windows test suites pass, the one-file EXE builds, and the 15-second packaged startup smoke passes. Full diff/security review and further UI/ChatGPT Web interaction work remain. The PR workflow intentionally does not publish an EXE artifact or release while this remains a draft.
- v0.3.70 disables arbitrary external-page navigation in Firefox because current checks cannot constrain redirects, DNS rebinding or subresource requests. Public search snippets remain available.
- v0.3.70 uses getMe and the public Eitaa page as no-send diagnostics. Because the provider does not document a no-send destination-type method, the owner must attest that the exact username is registered in the EitaaYar panel's channel list and is the intended public channel. Immediate text/file publication is then available only after exact payload review and final owner approval; scheduled outbound publication remains disabled.
- Automated tests simulate Marionette and ChatGPT page responses. They do not prove the owner's live Firefox session, authenticated ChatGPT page, current DOM selectors, UI responsiveness or public post delivery.


## 1. Launch and local persistence

1. Download only the published `Vitrin.exe` linked from the repository README.
2. Save it in a normal writable folder and double-click it; no terminal or Python command should be required.
3. Confirm the Persian RTL interface opens and displays the expected version.
4. Close and reopen the app. Confirm the local content library, channel profile and calendar remain available.
5. Confirm application data is kept under `%LOCALAPPDATA%\\VitrinAI`; do not delete or overwrite an existing profile.

## 2. Channel profile and scope

1. Open «مشخصات کانال».
2. Review the prefilled owner-approved defaults: «ویترین خلاق», `vitrin_Ai`, paying-customer-first audience, approved brand voice, content pillars and prohibited topics.
3. Confirm default CTA and format preferences remain blank; do not invent them. Edit only if the owner has a new explicit preference.
4. Save, reopen and confirm the values persist.
5. Confirm the mission selector contains only channel management, channel content, content marketing and market research.
6. Confirm no project intake, lead/order management, private inbox or personal-message workflow is exposed.

## 3. Eitaa Web — visible connection and public reading

1. Open Settings → AI → «اتصال Firefox» and confirm the existing default Firefox profile is selected automatically. If the owner explicitly saved another profile, only that profile may be reused. If the selected profile is already open in ordinary Firefox without Vitrin's Marionette bridge, close all Firefox windows for that profile once; Vitrin will reopen the same profile in controlled mode. A different profile must be refused.
2. Sign in manually on the official Eitaa Web page if required. Do not give Vitrin a password, cookie or verification code.
3. Run «بررسی اتصال و کانال». Confirm the UI distinguishes Firefox bridge status, login requirement and possible channel-page detection.
4. Confirm diagnostics do not display private message text or composer contents.
5. Public channel reading remains limited to the supported Eitaa public-page reader. Generic navigation from search results to arbitrary external pages is disabled in v0.3.70 until a request-enforcing network boundary is implemented.
6. Do not infer that a private channel, full archive or authenticated analytics have been read.

## 4. ChatGPT Web connection and automatic mission execution

1. Open Settings → AI → «اتصال Firefox». Confirm the selected Firefox profile is the existing default profile unless the owner explicitly chose another.
2. Select «اتصال و بررسی حساب ChatGPT». Vitrin should open the selected existing Firefox profile and verify the visible ChatGPT composer. If sign-in is required, complete it yourself in Firefox and repeat the check.
3. On the first «شروع» action, Vitrin should show a clear one-time consent dialog before automatic ChatGPT Web submission. Accepting it stores consent and starts visible ChatGPT automation in the selected Firefox profile. Declining it must move directly to the manual clipboard/import workflow without opening Firefox for background research. The same setting remains available under AI settings.
4. Start one harmless public-topic channel mission. Confirm the progress indicator starts, duplicate starts are disabled, and after consent the prompt is inserted and submitted in the visible ChatGPT page without manual Ctrl+V.
5. Wait for the answer to finish. Confirm Vitrin imports only the new response for that mission, saves a draft in the content library, and shows a clear success status. Confirm no channel post is published.
6. Start another harmless mission and use «توقف» before submission; verify no prompt is sent. If stopping after submission, verify the visible generation is stopped and no partial response is imported.
7. Disable automatic consent during a running task; verify the cancellation request is honored. With consent off, confirm the manual fallback remains available.
8. If Firefox cannot open the selected profile, confirm the mission stops before ChatGPT dispatch and gives the selected-profile recovery instruction; it must not open Firefox again and then show a second unrelated failure. If ChatGPT's UI changes or the composer/send control cannot be verified, confirm the app fails closed and does not claim success; the prompt remains available for manual submission/import.

## 5. Content creation and AI paths

1. Run «شروع چرخه کامل محتوا» once. If a public channel username is saved, confirm Vitrin reads only the bounded public snapshot; if reading fails or no username is saved, confirm the UI states that channel evidence is missing and continues without inventing analytics.
2. Confirm the performance summary distinguishes known and unknown view counts and labels topic-pillar grouping as lexical/keyword matching, not semantic classification.
3. Confirm public research results and source URLs are attached to the same mission; snippets/pages remain unverified evidence until checked.
4. Confirm the AI ranks topics, chooses one and returns the required `[[VITRIN_SELECTED_TOPIC_DRAFT]]` JSON block plus exactly one `VITRIN_CLAIM_EVIDENCE`, `VITRIN_SEMANTIC_REVIEW` and `VITRIN_DRAFT_SEMANTIC_REVIEW` block. Confirm missing/duplicate blocks, unregistered URLs, quotes absent from captured evidence, unsupported/uncertain review verdicts and unmapped final assertions are rejected without completing the mission. These ChatGPT Web review blocks are same-model self-review, not independent fact-checking; owner review remains mandatory.
5. Confirm the valid draft enters the content library as a draft only; no channel post is sent during the analysis/content cycle.
6. Create a separate harmless public-topic content mission using the saved channel profile.
7. For ChatGPT Web with one-time consent enabled, confirm Vitrin sends the prepared prompt through the visible Firefox page and imports only the new completed answer. If automatic execution is unavailable, use the explicit manual clipboard/import fallback.
8. Treat Groq as optional. Use it only after personally verifying all four gates: provider authorization, Free tier/no billing, ZDR actually enabled, and acceptance of U.S. processing.
9. Use only synthetic/public information in the first API test. Never send private customer data, credentials or confidential documents.
10. Confirm a failed quota/network request does not silently switch to a paid provider.
11. Confirm the generated output is a draft and that facts/sources are not represented as independently verified.

## 5. Drafts, revisions, media and QA

1. Open the content library and create a draft with a source URL.
2. Edit the draft and confirm revision history is retained.
3. Attach one harmless test image or document; confirm name, size and SHA-256 are displayed.
4. Change or remove the asset and confirm the library reflects the change.
5. Run the seven-point manual QA checklist. The draft must pass only when every criterion is explicitly marked yes.
6. Change one criterion to no and confirm the draft becomes blocked/not passed.
7. Confirm edits or asset changes invalidate any pending publication approval/schedule.

## 6. EitaaYar connection and owner-approved immediate publication

1. Open AI/connection settings and enter the EitaaYar token only in the local Vitrin field. Never paste it into chat, GitHub, logs or a document.
2. Enter the exact public channel username that is registered in the EitaaYar panel's channels list.
3. Confirm the bot is permitted to publish in that channel. Tick the owner attestation only after personally confirming that the destination is the intended public channel, not a group or personal account.
4. Save settings, then run the no-send connection check. It may call `getMe` and inspect the exact public Eitaa page. Confirm the bot identity and public page match; this diagnostic does not prove admin permission or API destination type by itself.
5. Confirm the token is stored locally using Windows DPAPI. Editing the token or channel username must clear the attestation and require a new diagnostic check.
6. Create one harmless test draft, complete the manual QA checklist, and confirm the exact text and media hashes.
7. Request publication. The approval window must show the exact channel username, complete message and attachment names/sizes/SHA-256. The Approve button must be enabled only when the current diagnostic, owner attestation and unique matching draft are valid.
8. Approve one harmless test post. Confirm one send attempt starts in the background and the UI remains responsive.
9. Confirm the API response reports `chat.type=public` and the exact same channel username. Then inspect the public channel manually and compare the resulting post with the approved payload.
10. If the send times out, the response mismatches, or the outcome is unclear, do not retry. Inspect the channel manually first; the one-shot claim intentionally blocks duplicate sends.
11. Confirm the public and low-level transport methods reject private/numeric destinations, and no private-message or personal-reply path is exposed.
12. Do not expect scheduled outbound publication in v0.3.70.

## 7. Scheduled publication — disabled in v0.3.70

Do not create a live EitaaYar schedule or expect queued posts to dispatch. The local calendar is for editorial planning only; scheduled outbound delivery remains disabled and queued records are failed locally before token access or network I/O.

## 8. Backup and recovery

1. Confirm the backup status is visible.
2. Create one manual backup and verify the success message.
3. Confirm scheduled backups run only while Vitrin is open.
4. Do not intentionally corrupt the working database. Use a disposable profile for destructive recovery simulations.

## 9. Acceptance record

Record only:
- exact Vitrin version shown in the app;
- numbered test step;
- visible error text;
- whether the app remained open.
Only perform the single harmless public test post described in section 6 after the exact destination, bot permission and final payload have been verified. Never repeat an ambiguous send.

Never send passwords, verification codes, API keys, bot tokens, private messages or screenshots containing secrets.
