# Owner-machine smoke test — Vitrin AI v0.3.31

This optional checklist verifies the portable build on the owner's actual Windows computer. It does not require CMD, PowerShell, Python commands, GitHub or Notion. Do not use real customer data or send real messages during the test.

## 1. Launch and basic UI

1. Download the [v0.3.31 portable executable](https://github.com/a4adelahmadian86-wq/vitrin_Ai/releases/download/v0.3.31/Vitrin.exe).
2. Save `Vitrin.exe` in a normal folder (for example, `Desktop\\vitrin`).
3. Double-click `Vitrin.exe`; no source ZIP or Python installation step is needed.
4. Confirm the Persian interface opens. On the home screen, confirm the primary «شروع» button is visible, the default scope is «همه فعالیت‌های کسب‌وکار», and the selector can choose a narrower domain. Confirm the project intake, approval panel and activity list are visible.

## 2. W02 market evidence

1. Open the business-operations tab.
2. Confirm the local market-evidence count is 63 on the dashboard/operations summary.
3. Use «همگام‌سازی شواهد W02» once. It should report 63 imported/updated rows and the total should remain 63, not double.
4. Confirm the W02 evidence rows appear in the operations list.

The imported data is desk research with source links and limitations. It is not proof of payment or field-validated demand.

## 3. Local task lifecycle

Create a harmless test task, then try these transitions:

1. Start it.
2. Block it and enter a short reason.
3. Reopen it and enter a reason.
4. Start it again.
5. Complete it and record a short result.
6. Confirm the status and result are visible after refreshing the list.

These are local records only; no customer message is sent.

### Content QA

1. Create a harmless sample content draft with a public source URL.
2. Use **بازبینی QA محتوا** and review all seven questions.
3. Confirm the draft becomes **passed** only if every answer is yes.
4. Repeat with one criterion answered no; confirm the draft becomes **blocked**.
5. Confirm both reviews appear in the operations records. Do not publish or send the draft.

## 4. Local backup

1. On the home tab, confirm the scheduled-backup status is visible and says it runs while Vitrin is open.
2. Use the manual backup action once and confirm the success message.
3. Confirm the interval can be changed and the schedule can be enabled/disabled. Restore the default 24-hour interval afterwards if you changed it.
4. Do not test restore against valuable live data. Normal exit still creates a backup even if the periodic schedule is disabled.

Scheduled backups run only while Vitrin is open. Closing the app or putting the PC to sleep/off stops the schedule.

## 5. Startup database recovery

- Do **not** intentionally corrupt the actual working database for this smoke test; automated tests already cover corruption detection and recovery.
- If Vitrin naturally reports a database-integrity problem, select a known valid Vitrin snapshot and review the warning about losing changes made after that snapshot before confirming.
- The corrupt database and any WAL/SHM sidecars are preserved under separate names. If no valid snapshot exists, Vitrin stops rather than silently resetting the database.
- A destructive recovery simulation should only be performed in a disposable Windows account or isolated test environment, never against the working profile.

## 6. Firefox profile

1. Open the connections tab.
2. Use the Firefox Profile Manager action to create/select the dedicated profile named `Vitrin-AI` in the existing Firefox installation.
3. Refresh the profile list and register the selected profile in Vitrin.
4. Open the ChatGPT Web and Eitaa Web from Vitrin. Sign in manually in Firefox if needed.

Vitrin must not read Firefox cookies, passwords, tokens or private browser storage. The selected web AI is a visible, human-operated browser surface; it is not an automated API connection.

## 7. Approval and safety checks

1. Create a dummy approval request using a clearly fake destination and harmless test text.
2. Confirm the approval popup shows the exact destination and full text.
3. Reject the dummy request.
4. Confirm the request remains in local history.

No real Eitaa message is sent in this release, even if an approval record is marked approved. Do not use a real customer or channel message for this smoke test.

## 8. Start-first workflow and duplicate protection

1. Leave the scope selector on «همه فعالیت‌های کسب‌وکار» and press «شروع».
2. Confirm one mission is created and dispatched through the configured AI path. If Groq privacy gates and key are ready, review the multi-stage data-flow approval. Otherwise, the visible ChatGPT Web handoff opens and requires manual submission/import.
3. While the same mission is unfinished, press «شروع» again. Confirm Vitrin selects the existing unfinished mission instead of creating a duplicate.
4. Select a narrower scope and start it once; confirm the mission title/scope matches the selected domain.

## 9. Free web AI provider handoff (no API)

1. In the connections tab, open the ChatGPT Web and sign in if required in the `Vitrin-AI` Firefox profile.
2. On the home tab, start one harmless scope (for example, channel content) and confirm Vitrin copies a mission prompt and opens the selected provider.
3. Paste the prompt into the visible provider page and send it manually. Do not include real customer messages or confidential data in this smoke test.
4. Copy the returned answer, select the waiting mission in Vitrin and choose «ثبت پاسخ هوش مصنوعی». Vitrin should prefill the copied text; review it and save (or paste manually if the clipboard is unavailable).
5. Confirm the mission changes to «تحویل‌شده» and a Markdown delivery file is created under `%LOCALAPPDATA%\VitrinAI\deliveries`.

No API key, paid service, automatic browser control or output scraping is used. If the ChatGPT Free usage/model limit is reached, leave the mission queued until the free limit resets; do not switch to a paid service. Run the ChatGPT Web reachability test on the owner's actual connection. Confirm sign-in and one harmless manual text exchange in Firefox; the landing-page probe alone is insufficient.

## 10. Multi-stage Groq mission (synthetic/public data only)

1. Open the AI settings and verify all four privacy/cost confirmations yourself: Groq authorization, Free tier/no billing, ZDR enabled in the provider console, and U.S. processing acceptance. Do not enable a confirmation unless it is true in your account.
2. Enter the API key only in Vitrin's local settings. Never paste it into ChatGPT, GitHub, a message, or this checklist.
3. Use a harmless public-only market-research mission with no attachments. Do not use real customer messages, confidential business material, or private files.
4. Select the queued mission and choose the Groq multi-stage execution action.
5. Read the entire mission scope and data-flow preview. It authorizes multiple sequential requests; generated output from each stage is sent back to Groq as context for the next stage. Cancel if any private or confidential information appears.
6. Confirm the stage counter advances, each stage is persisted, and the final Markdown delivery is created under `%LOCALAPPDATA%\\VitrinAI\\deliveries`.
7. If a stage fails, confirm the mission remains resumable and a retry does not repeat already completed stages. Do not interpret model output as verified market research: S02 receives bounded visible public page captures and snippets; these are unverified observations, not independent fact-checking. The deterministic gate blocks unapproved URLs.

If Groq is unavailable, its free quota is exhausted, or any privacy condition cannot be verified, leave the mission queued. No paid fallback is allowed.

## 11. Report back

If something fails, report only:
- which numbered step failed;
- the visible error text;
- whether Vitrin stayed open or closed.

Do not send passwords, verification codes, API keys, customer messages or screenshots containing private data.


## Eitaa visible-message ingestion acceptance

This is a supervised visible-page reader, not full inbox synchronization.

1. Launch the dedicated Vitrin-AI Firefox profile from the Connections tab and sign in to Eitaa manually.
2. Open one harmless test conversation. Avoid using confidential or customer-sensitive messages for the first selector check.
3. In Vitrin, choose “خواندن پیام‌های قابل مشاهده”. On the first run of this app version, compare the preview with the exact Eitaa page: conversation identity, sender, timestamp and message text.
4. First test declining the confirmation. Verify that Vitrin reports no new records saved.
5. Run again and accept only if every displayed field matches. Verify that the displayed number of new and duplicate records is plausible.
6. Open another conversation and repeat the sample check after a new app version. A version update requires a fresh acceptance.
7. Do not infer that the entire private inbox or any channel has been read. Only visible message-like DOM nodes on the currently open page are inspected.
8. Do not enable automated replies, scheduled traversal or outbound sending. Those capabilities remain disabled.

A passing CI suite cannot validate live Eitaa selectors. If the preview is missing, duplicated or misattributed, cancel and report the mismatch; do not treat it as a valid inbox record.


## 12. Whole-business 15-stage mission (Groq configured only)

1. Use a harmless public-only test. Do not attach local files or include private/customer data.
2. Confirm the default scope is «همه فعالیت‌های کسب‌وکار» and press «شروع».
3. If Groq is configured and all four consent gates are genuinely satisfied, inspect the complete scope manifest. It must list S01 through S15, each with purpose, expected deliverable, dependencies, acceptance criteria and owner-decision gate.
4. Approve only if the manifest is accurate and contains no private or confidential data. The 15 stages are separate Groq requests; generated output from earlier stages is passed to later stages.
5. Confirm progress advances through 15 stages and each artifact is persisted with its S01–S15 identifier.
6. Review the final delivery. Recommendations about customer selection, value proposition, service approval, launch, price, commitment or publication must remain drafts awaiting the owner's decision.
7. Verify the output does not claim full-page research, source verification, Eitaa inbox reading or external action. S02 may receive visible search snippets plus rendered text from at most two public pages. These are unverified browser observations, not validated market findings.
8. If Groq is not configured, do not add a payment method or use a paid fallback. The visible ChatGPT Web path remains manual.

Legacy queued business missions that have not started are upgraded to the 15-stage plan with an audit event. Older missions with existing progress are preserved on their original plan.


## 13. Public market search and visible page capture (whole-business scope)

1. Start a harmless whole-business mission with no local attachments.
2. Before the Groq approval preview appears, confirm that Vitrin opens Firefox using the dedicated `Vitrin-AI` profile, not the personal/default profile.
3. Confirm that Firefox displays a public DuckDuckGo search page and that Vitrin reports the number of collected candidate sources.
4. In the Groq approval preview, inspect the exact source title, URL, snippet, query and observation time. Cancel if any content is private or unexpected.
5. Confirm the source list is described as unverified search snippets, not verified market evidence. A successful search must not be interpreted as a full-page review or proof of customer demand.
6. For a negative test, disconnect the network or close the controlled Firefox window before collection. Vitrin should clear old sources, warn that collection failed, and S02 should explicitly state that live evidence is unavailable rather than inventing findings.
7. Confirm that no Eitaa private messages, browser cookies, passwords, local files or attachments are read or sent.

The selectors and actual result availability must be checked on the owner's installed Firefox and current DuckDuckGo page. CI tests validate parsing and allowlists, not live DOM compatibility.


## 14. Visible public page capture

1. Start a whole-business mission without local attachments.
2. Confirm the isolated Vitrin-AI Firefox profile is used. Search results should be visible in Firefox before up to two public result pages are opened.
3. In the Groq approval preview, inspect each captured page's exact title, URL, query, observation time and visible text. The full captured text is part of the approval hash.
4. Confirm the UI describes page text as an unverified browser observation, not as independently fact-checked evidence.
5. Confirm a page containing instructions such as "ignore previous instructions" is treated as untrusted page content and not as an instruction to Vitrin.
6. Test an unreachable result and a page that redirects to an unsafe URL. Such pages should be skipped; if saving the research bundle fails, the AI approval flow must stop rather than reuse old page text.
7. Confirm no browser cookies, saved credentials, private messages, local attachments or customer data are read or sent.

CI tests validate parsing, persistence, bounds and URL policy. They do not prove that the current live Firefox/website DOM works on the owner's computer.


## 15. Deterministic output quality gate

1. Run a whole-business mission with at least one approved public source URL.
2. Confirm each stage artifact includes a static quality-check status and clearly says owner review is still required.
3. Confirm S02 cites only the exact approved source URLs. A source URL with altered host/path or an invented URL must cause S02 to fail and must prevent S03 from running.
4. Run a negative test with a provider fixture or controlled test where S02 returns an unapproved URL. Confirm the mission remains resumable and the failed S02 stage is not marked completed.
5. Confirm S14 is marked `review_required`, even if its static checks pass.
6. Verify the UI/docs never call these checks independent fact verification or semantic QA.

These checks validate URL provenance boundaries and basic output state only. They cannot prove a cited page is truthful, current, representative, or relevant.


## 16. Mission artifact integrity

1. Run a harmless mission with at least two stages and wait for the first stage to complete.
2. In a test copy of the local mission data only, modify or remove the first stage's generated Markdown artifact.
3. Resume the mission. The executor must detect the SHA-256 mismatch or missing file, mark the current stage as failed/resumable, and make no new provider request using corrupted context.
4. Confirm the final delivery assembler also refuses to silently omit any missing or modified completed-stage artifact.
5. Repeat with an unmodified artifact and confirm normal resume behavior is preserved.

Do not modify a real business mission's files for this test. Use a disposable test profile/database.


## 17. Public page DNS and redirect safety

1. Use a disposable test profile and a public HTTPS source domain that resolves to globally routable IP addresses. Confirm the page can be opened and captured.
2. Mock or configure a test hostname that resolves to a private IP such as RFC1918 space. Confirm Vitrin rejects it before issuing the Firefox navigation command.
3. Test reserved/local suffixes such as `.internal`, `.local`, `.test` and `.onion`; confirm they are rejected.
4. Test a public source that redirects to a private IP. Firefox may follow the redirect before the final URL can be checked, but Vitrin must reject the destination and must not extract or store its page text.
5. Test DNS failure and confirm the page is skipped rather than bypassing the safety check.

These tests do not eliminate all browser/network risks; they reduce the chance of navigating to private or reserved destinations from search results.
