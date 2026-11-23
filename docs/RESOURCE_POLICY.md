# Resource and installation policy

## Confirmed target
- Windows 10, 64-bit.
- Python 3.14.10 and pip are already installed.
- Use the Python standard library for the core wherever possible.
- Zero budget: no local LLM, Ollama, Docker, WSL, database server, API key, paid API, paid AI provider, subscription, billing setup, or paid fallback.
- Primary AI path: ChatGPT Web at https://chatgpt.com/ using the owner's existing free account in the installed Firefox browser. The official Free tier includes everyday text chat; model access, advanced tools, rate limits and response speed can vary. When a free limit is reached, wait for reset. Never upgrade, pay, or silently switch to a paid path.
- No alternative provider is bundled as a recommended fallback until it has been evaluated for answer quality, free-tier conditions, privacy, speed and actual reachability on the owner's connection.
- SQLite is included with Python.
- Keep the coordinator lightweight and idle when not in use.
- Launch browser work only when requested.
- The persistent Firefox profile, session, cache, database and runtime files stay outside Git under %LOCALAPPDATA%\\VitrinAI.

## Browser profile
Use the installed Firefox with a dedicated persistent profile named Vitrin-AI. Eitaa Web and ChatGPT Web are opened in that profile. The owner signs in directly in Firefox. For AI missions, Vitrin copies a prepared prompt to the clipboard and opens ChatGPT Web; the owner manually submits it and imports the returned answer. The application must not automate provider websites or copy/inspect cookies, passwords, tokens or private browser storage.

## Access verification
The owner has reported that ChatGPT Web works on their Iranian internet connection without a VPN. Vitrin therefore treats ChatGPT Web as the selected primary path. Its local reachability probe checks only whether the landing page responds from the current PC; it does not inspect VPN state, verify sign-in, send a prompt, or guarantee service availability. Run the probe on the actual connection. Do not infer network availability from country lists or third-party claims.

## Privacy
ChatGPT Free conversations are governed by the account's Data Controls and OpenAI privacy terms. Before using real customer or confidential data, review Data Controls and applicable consent requirements. Do not send passwords, payment credentials, sensitive personal data, or customer-private conversations without a clear lawful basis and authorization.

## Startup
The owner-facing launcher is start_vitrin.bat, opened by double-click. No routine CMD or PowerShell use is part of the product experience.

## Security note
Windows 10 Home/Pro reached end of support on October 14, 2025. Before authenticated sessions or sensitive customer data are stored on this machine, the owner should assess Windows 11 eligibility or Microsoft's Consumer ESU availability. Until the OS security situation is addressed, keep account interaction limited and avoid storing sensitive customer data. Official guidance: https://support.microsoft.com/en-us/windows/deployment/updates-lifecycle/windows-10-support-has-ended-on-october-14-2025

## Resource target
Negligible CPU/RAM while idle; no background model process; no large model downloads; no automatic dependency installation or update.
