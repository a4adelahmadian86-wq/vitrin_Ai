# Resource and installation policy

## Confirmed target
- Windows 10, 64-bit.
- Python 3.14.10 and pip are already installed.
- Use the Python standard library for the core wherever possible.
- No local LLM, Ollama, Docker, WSL, database server, API key, paid API or paid AI provider. Use the owner's existing ChatGPT Free web session only.
- SQLite is included with Python.
- Keep the coordinator lightweight and idle when not in use.
- Launch browser work only when requested.
- The persistent Firefox profile, session, cache, database and runtime files stay outside Git under %LOCALAPPDATA%\\VitrinAI.

## Browser profile
Use the installed Firefox with a dedicated persistent profile named Vitrin-AI. Eitaa Web and ChatGPT web are opened in that profile. The owner signs in directly in Firefox. For AI missions, Vitrin copies a prepared prompt to the clipboard and the owner manually sends it in ChatGPT Web and imports the returned answer. The application must not automate the ChatGPT website or copy/inspect cookies, passwords, tokens or private browser storage.

## Startup
The owner-facing launcher is start_vitrin.bat, opened by double-click. No routine CMD or PowerShell use is part of the product experience.

## Security note
Windows 10 Home/Pro reached end of support on October 14, 2025. Before authenticated sessions or sensitive customer data are stored on this machine, the owner should assess Windows 11 eligibility or Microsoft's Consumer ESU availability. Until the OS security situation is addressed, keep account interaction limited and avoid storing sensitive customer data. Official guidance: https://support.microsoft.com/en-us/windows/deployment/updates-lifecycle/windows-10-support-has-ended-on-october-14-2025

## Resource target
Negligible CPU/RAM while idle; no background model process; no large model downloads; no automatic dependency installation or update.
