# Resource and installation policy

## Confirmed target
- Windows 10, 64-bit.
- Python 3.14.10 and pip are already installed.
- Use the Python standard library for the core wherever possible.
- Zero budget: no local LLM, Ollama, Docker, WSL, database server, paid API, paid AI provider, subscription, billing setup, or paid fallback. Groq is an optional Free-tier API candidate only after explicit owner consent; it is not required for the ChatGPT Web path.
- ChatGPT Web remains the primary manual handoff. Groq is optional and remains locked until the owner explicitly authorizes Groq, confirms Free-only status, personally enables ZDR, accepts U.S. processing, and stores a key locally. No private, customer-confidential or personal data is sent through the API.
- GPT-OSS 120B is the primary model candidate for quality-sensitive tasks. Qwen 3.8 27B is Preview and evaluation-only; it is not a production fallback. Model routing remains provisional until a Persian benchmark is completed.
- No paid provider, paid model, billing setup, paid fallback, or automatic upgrade is permitted. A 429 or provider failure must stop the request; do not switch to another provider or tier.
- Only public or anonymized data may be sent through the current API adapter.
- Production model selection is restricted to openai/gpt-oss-120b and openai/gpt-oss-20b. Retired Llama 3.1 8B Instant and Llama 3.3 70B Versatile and Preview-only models are rejected; a legacy/tampered saved ID falls back to the primary production model. Verify the live official model catalogue before changing this allowlist. Customer-private and confidential data are rejected even after the consent gates are enabled.
- SQLite is included with Python.
- Keep the coordinator lightweight and idle when not in use.
- Launch browser work only when requested.
- The persistent Firefox profile, session, cache, database and runtime files stay outside Git under %LOCALAPPDATA%\\VitrinAI.

## Browser profile
Use the installed Firefox with a dedicated persistent profile named Vitrin-AI. Eitaa Web, public research and ChatGPT Web are opened in that profile. An existing Marionette session is reused only after its reported profile path exactly matches Vitrin-AI; otherwise Vitrin refuses to attach. The owner signs in directly in Firefox. For AI missions, Vitrin prepares the prompt and opens ChatGPT Web; the owner manually submits it and imports the returned answer. The application must not automate provider websites or copy/inspect cookies, passwords, tokens or private browser storage.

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
