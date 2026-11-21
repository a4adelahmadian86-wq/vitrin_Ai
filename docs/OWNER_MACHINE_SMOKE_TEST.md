# Owner-machine smoke test — Vitrin AI v0.3.2

This checklist verifies the portable build on the owner's actual Windows computer. It does not require CMD, PowerShell, Python commands, GitHub or Notion.

## 1. Launch and basic UI

1. Download the portable ZIP from the [v0.3.2 release](https://github.com/a4adelahmadian86-wq/vitrin_Ai/releases/tag/v0.3.2).
2. Extract it to a normal folder (for example, `Desktop\\vitrin`).
3. Open the extracted `Vitrin` folder and double-click `Vitrin.exe`.
4. Confirm the Persian interface opens and the tabs can be selected: خانه، کارها و پروژه‌ها، تأیید پیام‌ها، اتصال‌ها، مسیر تحقق هدف، عملیات کسب‌وکار، هوش مصنوعی.

## 2. Local task lifecycle

Create a harmless test task, then try these transitions:

1. Start it.
2. Block it and enter a short reason.
3. Reopen it and enter a reason.
4. Start it again.
5. Complete it and record a short result.

Confirm the displayed status changes. These are local records only; no customer message is sent.

## 3. Local backup

1. On the home tab, confirm the scheduled-backup status is visible.
2. Use **پشتیبان‌گیری** once and confirm the success message.
3. Do not test restore against valuable live data. Restore testing is already covered by automated tests; a local restore replaces the current local database.

Scheduled backups run only while Vitrin is open. The default interval is 24 hours. Closing the app or putting the PC to sleep/off stops the schedule; a normal exit still creates a backup.

## 4. Firefox profile

1. Open the connections tab.
2. Use the Firefox Profile Manager action to create/select the dedicated profile named `Vitrin-AI` in the existing Firefox installation.
3. Refresh the profile list and register the selected profile in Vitrin.
4. Open ChatGPT Web and Eitaa Web from Vitrin. Sign in manually in Firefox if needed.

Vitrin must not read Firefox cookies, passwords, tokens or private browser storage. ChatGPT Web is a visible, human-operated browser surface; it is not an automated API connection.

## 5. Approval and safety checks

1. Create a dummy approval request using a clearly fake destination and harmless test text.
2. Confirm the approval popup shows the exact destination and full text.
3. Reject the dummy request.
4. Confirm the request remains in the local history.

No real Eitaa message is sent in this release, even if an approval record is marked approved. Do not use a real customer or channel message for this smoke test.

## 6. AI-provider safety

- Leave Groq authorization and all provider consent controls unchanged unless a separate decision has been made.
- Do not paste an API key into chat or into GitHub.
- No AI-provider request is required for this smoke test.

## 7. Report back

If something fails, report only:
- which numbered step failed;
- the visible error text;
- whether Vitrin stayed open or closed.

Do not send passwords, verification codes, API keys, customer messages or screenshots containing private data.
