# Owner-machine acceptance test — current channel-content product

Last reconciled: 2026-12-12.

## Important version gate

- Latest published Preview: `v0.3.69`. It is not owner-accepted.
- Next engineering candidate: `v0.3.70` on branch `fix/channel-safety-and-atomic-publication-v0369`. **Do not begin owner-machine acceptance yet.** The candidate still needs Linux/Windows CI, packaged EXE startup verification, full diff review and further UI/ChatGPT Web interaction work.
- v0.3.70 disables arbitrary external-page navigation in Firefox because current checks cannot constrain redirects, DNS rebinding or subresource requests. Public search snippets remain available.
- v0.3.70 disables all EitaaYar text/file publication and scheduled sending until a documented no-send API preflight can prove the resolved destination is a public channel. A public Eitaa page plus `getMe` is not that proof.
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
3. On the first «شروع» action, Vitrin should show a clear one-time consent dialog before opening Firefox for public research. Accepting it stores consent and starts visible ChatGPT automation; declining it must leave the manual clipboard/import workflow active. The same setting remains available under AI settings.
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

## 6. EitaaYar connection — sending disabled in v0.3.70

1. Open AI/connection settings and enter the EitaaYar token only in the local Vitrin field. Never paste it into chat, GitHub, logs or a document.
2. Confirm the token is stored locally using Windows DPAPI.
3. Run `getMe` only to inspect the bot identity; this does not verify destination type.
4. Confirm the saved username matches the intended public channel. The public page reader proves only that a public page exists, not that the API resolves the outgoing request to that same channel.
5. In v0.3.70, all public `sendMessage` and `sendFile` calls are blocked before network I/O. Do not attempt a live send. The approval UI must show publication as disabled.
6. Scheduled publication is also disabled. Existing schedules must not dispatch.
7. Re-enable sending only after an authoritative, documented, no-send channel-type preflight exists and regression tests prove it.

## 7. Scheduled publication — disabled in v0.3.70

Scheduled EitaaYar dispatch is disabled for the same channel-type preflight reason. Do not create a live schedule or expect a queued post to dispatch. Existing schedule records remain local; no outbound request should occur.

1. Create a harmless test draft and pass all seven QA checks.
2. Configure the exact EitaaYar destination and run the no-send connection/channel test. Confirm `getMe` and the public-channel check succeed for that exact saved username; a token alone is not sufficient. The verification is bound to the exact token fingerprint and settings generation; saving/replacing the token or channel invalidates it. v0.3.63 binds this verification to the token fingerprint and settings revision, so any later token/destination change requires a fresh check.
3. Choose a future time only after that verification succeeds. Confirm both immediate and scheduled sends revalidate the same token-bound verification at send time. Confirm the selected wall-clock time is valid for the computer's timezone on that target date; Vitrin must reject nonexistent or ambiguous daylight-saving transition times. Then inspect the separate review window: full text, exact destination, local time, and each media name/size/SHA-256.
4. Decline once and confirm no schedule is created.
5. Repeat and explicitly approve only the harmless test payload.
6. Keep Vitrin open and online through the scheduled time. The local dispatcher polls every 30 seconds; it does not run while the PC is off/asleep.
7. Confirm the schedule transitions to sending and then to the API result state. Inspect the public channel manually.
8. Confirm a schedule more than 15 minutes late expires rather than publishing stale content.
9. Confirm an interrupted/ambiguous send is never automatically retried. Check the channel manually before any further action.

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
- whether the app remained open;
- whether the public test post is visible (yes/no/unknown).

Never send passwords, verification codes, API keys, bot tokens, private messages or screenshots containing secrets.
