# Windows setup and owner-machine acceptance — Vitrin v0.3.57

## Download and launch

1. Download `Vitrin.exe` from the [v0.3.57 GitHub Release](https://github.com/a4adelahmadian86-wq/vitrin_Ai/releases/tag/v0.3.57).
2. Save it in a normal writable folder, for example `Desktop\\Vitrin`.
3. Double-click `Vitrin.exe`.

The portable EXE does not require Python, CMD, PowerShell, dependency installation or extraction of a ZIP package.

## Local data and Firefox profile

- Vitrin's local database, settings, content library, approval records and backups are stored below `%LOCALAPPDATA%\\VitrinAI`.
- Firefox remains the owner's installed browser. The dedicated `Vitrin-AI` profile is registered in Firefox's existing `%APPDATA%\\Mozilla\\Firefox\\profiles.ini`; if Vitrin creates it, the profile directory is under Firefox's own `Profiles` directory.
- Vitrin never copies or reads cookies, passwords, authentication tokens or private browser storage.
- When the Marionette port is already open, Vitrin reads the reported profile identity and reuses the session only if its path matches `Vitrin-AI`. It opens a new tab. If another profile owns the port, Vitrin refuses to attach.

## Default channel profile

The first-run profile is prefilled only with prior owner-approved choices: channel name `ویترین خلاق`, public username `vitrin_Ai`, paying-customer-first audience, approved brand voice, content pillars and prohibited topics. Default CTA and format preferences remain blank intentionally; the app does not guess them. The owner can edit the profile from «مشخصات کانال».

## Browser and AI paths

- Sign in manually to Eitaa Web or ChatGPT Web inside the dedicated Firefox profile.
- ChatGPT Web is a manual handoff: Vitrin prepares the prompt and opens the site; the owner submits it and imports the response. Vitrin does not scrape the provider website.
- Groq is optional. Do not activate it unless the owner has explicitly accepted the provider, Free-tier, Zero Data Retention and U.S.-processing gates. Production model selection is restricted to GPT-OSS 120B and GPT-OSS 20B. Retired Llama models and Preview models are excluded from production. Never add billing or use a paid fallback.
- Eitaa Web diagnostics are presence/metadata-only. The separate public reader can read bounded public-channel posts; it does not read private inboxes or authenticated-only analytics.

## EitaaYar connection and publication

If no EitaaYar destination is saved, the destination field is prefilled from the approved channel profile (`vitrin_Ai`). A previously saved destination takes precedence. The prefill does not mark the destination verified and does not enable sending.

- EitaaYar is a separate API integration, not the Firefox session. Enter the token only in Vitrin's local settings; it is protected with Windows DPAPI.
- Run the no-send connection check (`getMe` plus the public-channel page check) and verify the exact public channel username.
- Immediate and scheduled channel publication are supported only after the destination is verified and the owner approves the exact text, destination and media hashes.
- A timeout or ambiguous result is never automatically retried. Inspect the public channel manually before taking further action.
- Scheduled publication is dispatched locally. Vitrin must remain open and the PC must remain online at the scheduled time.

## Current limitations

- Live authenticated EitaaYar delivery to the owner's actual channel has not yet been verified from the owner's machine.
- ChatGPT Web execution remains manual; no automatic website scraping or unattended submission.
- No private inbox reading, personal direct messages, customer/project execution, order management or payment actions are part of the active product.
- CI and packaged-startup tests do not replace the owner's account-authorization and one-post acceptance test.
- The app cannot dispatch local schedules while Windows is off or asleep.
