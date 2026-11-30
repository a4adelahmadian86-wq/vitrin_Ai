# Owner-machine acceptance test — Vitrin AI v0.3.47

This checklist validates the Windows portable build on the owner's computer. It must be performed with a disposable/test Eitaa channel first. Do not share API keys, passwords, verification codes, private messages, or customer data.

## 1. Install and launch

1. Download the v0.3.47 `Vitrin.exe` only after the release asset is published.
2. Save it in a normal writable folder and launch by double-clicking; Python is not required.
3. Confirm the Persian home screen opens and shows **چرخه خودکار محتوا**.
4. Confirm the app title shows v0.3.47.
5. Close and reopen once; confirm the local database and channel profile persist.

## 2. Configure the channel profile

1. Open **مشخصات کانال**.
2. Enter the channel name/topic, audience, brand voice, content pillars, forbidden topics/claims, default CTA, and format preferences.
3. If the channel is public, enter its public username without `@`. This field is optional.
4. Save and reopen the profile to verify persistence.
5. Do not enter private subscriber information or private messages.

## 3. Configure EitaaYar (no message is sent)

1. Open **تنظیم اتصال هوش مصنوعی** and locate **اتصال مستقیم انتشار کانال از طریق ایتایار**.
2. Enter the EitaaYar bot token and the exact destination identifier from the EitaaYar panel. A public channel username or numeric panel ID is accepted.
3. Save the connection. The token must be stored encrypted with Windows DPAPI; it must not be displayed again after saving.
4. Run **آزمون امن اتصال (بدون ارسال پیام)**.
5. Confirm that `getMe` returns the bot identity. This verifies the token/API connection only; it does not prove that the configured channel identifier is correct or that the bot has posting permission.
6. In the EitaaYar panel, independently verify the exact channel destination and bot posting permission. Do not test against a real audience.

## 4. Configure the model API (optional)

1. If using Groq, verify the account's actual plan and data controls yourself before enabling the corresponding consent switches.
2. Enter the API key only in Vitrin. It must be stored encrypted with Windows DPAPI.
3. Select either GPT-OSS 120B (quality-first) or GPT-OSS 20B (faster).
4. The Qwen evaluation model is not available for production generation.
5. Run the short connection/quality test with synthetic prompts only.
6. If Groq is not configured, the ChatGPT Web path remains a manual handoff: submit the prompt yourself and import the returned response into Vitrin. Do not interpret the manual path as automatic API execution.

## 5. Run the one-click content cycle

1. Use a public test channel username in the saved profile if one is available.
2. Press **شروع چرخه خودکار محتوا** once.
3. Confirm Vitrin reads only the public channel page and displays the number of visible posts, pages read, and known/unknown view counts.
4. Confirm the analysis distinguishes unavailable view counts from zero views. It must not invent follower count, unique reach, reactions, comments, or engagement rate.
5. Confirm public research is gathered from bounded visible search results and up to three public pages. Treat those observations as unverified until reviewed.
6. Confirm the analysis produces prioritized topic ideas and a seven-day editorial plan, then selects a topic and creates one structured draft.
7. Confirm the exact new draft opens in the content library. The full analysis report must remain available separately.
8. If public channel retrieval fails or no public username is configured, confirm the workflow continues from the saved channel profile and public research rather than inventing analytics.
9. Press the one-click action again while the same mission is active; confirm it does not create a duplicate mission.

## 6. Review and quality-check the draft

1. Review the selected topic, title, full post body, CTA, hashtags, and source URLs.
2. Confirm every attached source URL belongs to the public research collected for that mission. Reject invented or unrelated sources.
3. Edit the draft if needed and inspect revision history.
4. Add at most one media file for this release. Confirm files larger than 20 MB are rejected.
5. Run the content QA checklist. A draft must not become publishable unless every required criterion passes.
6. Confirm a failed QA result blocks publication.

## 7. Immediate publication — test channel only

1. Use only a test channel whose audience is controlled.
2. Select a QA-passed draft and choose **ارسال به کانال ایتا**.
3. Inspect the complete approval window: exact destination, full text, title/metadata, and attached media.
4. Reject once and confirm no API send is made.
5. Start a new approval and approve only after confirming the exact text and destination.
6. Confirm Vitrin requires a valid EitaaYar response with a message ID and matching destination identity before reporting success.
7. Open the test channel and verify the actual published post and media.
8. If the response is ambiguous or times out, confirm Vitrin does not retry automatically. Check the channel manually before taking any further action.

## 8. Server-side scheduled publication — test channel only

1. Prepare a QA-passed test draft with no more than one media file.
2. Add it to the content calendar and choose a future local date/time.
3. Inspect the final confirmation window: exact destination, complete text, media name/hash, and scheduled local time.
4. Confirm the action explicitly states that the schedule will be queued on EitaaYar's server.
5. Approve once and confirm Vitrin stores the returned EitaaYar message/schedule ID and matching destination.
6. Confirm the calendar state becomes **در صف سروری ایتایار**.
7. After successful server acceptance, close Vitrin. The EitaaYar server, not the local app, owns the scheduled dispatch.
8. Verify the queued item in the EitaaYar panel. If cancellation or editing is needed, do it in that panel; the public API does not expose schedule cancellation to Vitrin.
9. After cancelling in the panel, explicitly record that cancellation in Vitrin before editing the draft.
10. If the API response is ambiguous, confirm the draft remains locked. Inspect the EitaaYar queue manually and resolve the ambiguity explicitly in Vitrin. No automatic retry is allowed.

## 9. Scope and privacy checks

- No business project execution, sales workflow, private inbox reading, or personal user messaging should be started by the content cycle.
- Public-channel analytics must use only visible public posts and report their coverage limits.
- Firefox is optional for public research and manual web-AI handoff; EitaaYar API is the publishing connection.
- API tokens must never appear in logs, reports, screenshots, or generated content.
- No automatic paid model fallback or billing activation is allowed.

## 10. Report a failure

Report only:
- Vitrin version;
- numbered step that failed;
- exact visible error text;
- whether the app remained open;
- whether EitaaYar shows the item in its queue or channel.

Never send credentials, tokens, private messages, customer data, or screenshots containing secrets.
