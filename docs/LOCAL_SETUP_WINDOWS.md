# Windows local startup and first smoke test

## Portable app

1. Download the Vitrin Windows portable ZIP supplied with this project handoff.
2. Extract the ZIP to a normal folder, for example `Desktop\Vitrin`.
3. Open the extracted `Vitrin` folder and double-click `Vitrin.exe`.

No Python installation, CMD, PowerShell, or dependency installation is needed for the portable package.

## Local data

The first launch creates:
- `%LOCALAPPDATA%\VitrinAI\data\vitrin.sqlite3` — tasks, workflow stages, settings and approval records;
- `%LOCALAPPDATA%\VitrinAI\FirefoxProfiles\Vitrin-AI` — dedicated Firefox profile if no registered profile with that name already exists;
- `%LOCALAPPDATA%\VitrinAI\secrets` — encrypted provider credentials, only if the owner later configures one;
- `%LOCALAPPDATA%\VitrinAI\backups` — verified SQLite snapshots.

The application creates normal-exit and manual backups, retaining the latest 20 snapshots. A guided restore screen is not implemented yet.

## Firefox profile and accounts

1. In Vitrin, open the **اتصال‌ها** tab.
2. Select **باز کردن ایتا وب** and **باز کردن ChatGPT**.
3. Firefox opens the dedicated profile named **Vitrin-AI**. If the profile did not previously exist, Firefox creates and registers it on first use.
4. Sign in directly inside Firefox if needed. Do not send passwords or verification codes in ChatGPT.

The app does not read cookies, passwords, tokens, or private browser storage. ChatGPT Web remains a manual browser surface; its output is not scraped or automatically extracted.

## AI provider

The **هوش مصنوعی** tab contains a disabled Groq Free Plan candidate. Do not activate it unless the owner has explicitly decided to accept the provider terms, U.S. processing, Free-tier limitations, and Zero Data Retention setup. If later approved, enter the API key only in Vitrin's masked local dialog; it is encrypted with Windows DPAPI and must never be pasted into chat. Never upgrade to a paid plan or add a payment method under the zero-budget constraint.

No API request is sent until all consent flags, the encrypted key, and a direct test action are present.

## Approval and Eitaa

- Pending outbound-message requests create an in-app popup while Vitrin is open.
- Closing the popup is not approval; the request remains pending.
- The exact destination, complete text and attachment hashes are shown.
- Approving records permission only. Actual Eitaa sending is not implemented or enabled.
- There is no guaranteed notification while Vitrin is closed or the PC is off/asleep.

## Current limitations

This is a tested local desktop foundation, not the completed autonomous business robot. AI task execution, business research execution, browser task automation, Eitaa reading/sending, customer/order/project workflows, restore UI, crash recovery, scheduled backups and external alerts remain incomplete.

The local runtime cannot work while the PC is off or asleep. No 24/7 guarantee is made.
