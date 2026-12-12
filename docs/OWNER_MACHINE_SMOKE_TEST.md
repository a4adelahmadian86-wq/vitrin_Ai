# Owner-machine acceptance test — current channel-content product

Last reconciled: 2026-12-12.

## Important version gate

- Latest published Preview: `v0.3.69`. It is not owner-accepted.
- Next engineering candidate: `v0.3.70` on branch `fix/channel-safety-and-atomic-publication-v0369`. **Do not begin owner-machine acceptance yet.** Linux and Windows test suites pass, the one-file EXE builds, and the 15-second packaged startup smoke passes. Full diff/security review and further UI/ChatGPT Web interaction work remain. The PR workflow intentionally does not publish an EXE artifact or release while this remains a draft.
- v0.3.70 disables arbitrary external-page navigation in Firefox because current checks cannot constrain redirects, DNS rebinding or subresource requests. Public search snippets remain available.
- v0.3.70 uses getMe and the public Eitaa page as diagnostics only. The provider does not document a no-send destination-type method, so the owner-attestation control is disabled, all text/file publication and approval actions are blocked, and no live post may be attempted.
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

### Manual fallback and Firefox concurrency

- If first-run automatic submission is declined, verify the manual prompt handoff is available.
- If the selected Firefox profile is busy or cannot open, verify the exact prompt is copied to the clipboard and the app explains how to continue manually.
- While ChatGPT Web is active, start an Eitaa Web connection check; verify the second operation reports that Firefox is busy instead of navigating the shared profile concurrently.
- After the assistant response, verify the result returns to Vitrin and is stored as a local draft with provenance; no publication is triggered.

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

### Manual draft copy

1. Open a generated draft in the content library.
2. Select «کپی متن پست» and confirm the exact visible draft body is copied.
3. Confirm the UI explains that EitaaYar publishing is disabled in this candidate and attached media must be uploaded manually.
4. Verify the disabled EitaaYar publication button cannot create an approval or send request.
5. Confirm local draft saving, revision history, media hash checks and the manual QA checklist remain usable.

## 6. EitaaYar — diagnostics only; publication disabled

1. Do not attempt to publish a text post or upload a file in v0.3.70.
2. If the owner has chosen to configure diagnostics, enter the EitaaYar token only in the local Vitrin field. Never share it in chat, GitHub, logs, screenshots or documents.
3. Enter the exact public channel username for the read-only public-page check.
4. Save settings and run the no-send diagnostic. It may call `getMe` and inspect the public Eitaa page only.
5. Confirm the UI states that the result is diagnostic-only and that outbound text/file publication is disabled.
6. Confirm the owner-attestation control is disabled and legacy attestation markers are cleared when settings are saved.
7. Confirm the approval window's EitaaYar publication button is disabled. A direct approval attempt must not change approval state or create a publication claim.
8. Confirm direct publication and historical scheduled-publication entry points stop before token access, worker creation or network I/O.
9. Do not use the provider's `/testApi` page or a real channel post as a substitute for a documented no-send destination-type preflight.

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
Do not perform any public test post in v0.3.70. Record only the version, diagnostic UI state and any error text; no outbound EitaaYar request should occur.

Never send passwords, verification codes, API keys, bot tokens, private messages or screenshots containing secrets.
