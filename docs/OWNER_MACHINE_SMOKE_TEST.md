# Owner-machine smoke test — Vitrin AI v0.3.10

This optional checklist verifies the portable build on the owner's actual Windows computer. It does not require CMD, PowerShell, Python commands, GitHub or Notion. Do not use real customer data or send real messages during the test.

## 1. Launch and basic UI

1. Download the [v0.3.10 portable release](https://github.com/a4adelahmadian86-wq/vitrin_Ai/releases/tag/v0.3.5).
2. Extract it to a normal folder (for example, `Desktop\\vitrin`).
3. Open the extracted `Vitrin` folder and double-click `Vitrin.exe`.
4. Confirm the Persian interface opens and these tabs can be selected: خانه، کارها و پروژه‌ها، تأیید پیام‌ها، اتصال‌ها، مسیر تحقق هدف، عملیات کسب‌وکار، هوش مصنوعی.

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

## 8. Free web AI provider handoff (no API)

1. In the connections tab, open the ChatGPT Web and sign in if required in the `Vitrin-AI` Firefox profile.
2. On the home tab, start one harmless scope (for example, channel content) and confirm Vitrin copies a mission prompt and opens the selected provider.
3. Paste the prompt into the visible provider page and send it manually. Do not include real customer messages or confidential data in this smoke test.
4. Copy the returned answer, select the waiting mission in Vitrin and choose «ثبت پاسخ هوش مصنوعی». Vitrin should prefill the copied text; review it and save (or paste manually if the clipboard is unavailable).
5. Confirm the mission changes to «تحویل‌شده» and a Markdown delivery file is created under `%LOCALAPPDATA%\VitrinAI\deliveries`.

No API key, paid service, automatic browser control or output scraping is used. If the ChatGPT Free usage/model limit is reached, leave the mission queued or switch to no alternative provider; never enable a paid fallback. Run the ChatGPT Web reachability test on the owner's actual connection. Confirm sign-in and one harmless manual text exchange in Firefox; the landing-page probe alone is insufficient.

## 9. Report back

If something fails, report only:
- which numbered step failed;
- the visible error text;
- whether Vitrin stayed open or closed.

Do not send passwords, verification codes, API keys, customer messages or screenshots containing private data.
