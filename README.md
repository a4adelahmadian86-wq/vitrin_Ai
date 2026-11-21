# Vitrin AI — local business operations system

## Mission
The product is intended to help build and operate the Vitrin business defined in «سند جامع شناخت مسئله و نیاز». It is not merely a chatbot or content scheduler: its target capabilities include market research, brand/content production and QA, audience and lead operations, approved services/products, order assessment, project delivery, customer communication, analytics and reliable operation.

The problem/needs document is the business source of truth. Vitrin remains independent from Farast for now.

## Owner experience
The target product is a Persian RTL Windows desktop application. Routine use happens inside Vitrin; the owner should not need CMD, PowerShell, Python commands, GitHub, Notion, a database console or provider dashboards.

The application uses the installed Firefox with one persistent dedicated profile named Vitrin-AI. Eitaa is accessed through Eitaa Web (https://web.eitaa.com/), not EitaaYar. ChatGPT web can be opened in the same profile after the owner signs in. The application does not read cookies, passwords, tokens or private browser storage.

## Current local foundation
- Double-click launcher: start_vitrin.bat
- Persian desktop shell with dashboard, tasks, approvals and browser connections.
- Local SQLite persistence under %LOCALAPPDATA%\\VitrinAI, outside the repository.
- Exact-message approval records; editing creates a new pending request.
- Firefox profile launcher for Eitaa Web and ChatGPT.
- No outbound messages are sent in this foundation. Approvals are recorded only.

## Current verified engineering status\n- Native 15-stage workflow state engine with dependency and evidence gates.\n- Approval payloads bind to SHA-256 hashes of attachment bytes; payload re-verification is available before any future send adapter.
- Verified SQLite snapshots are created manually or on normal exit, with the latest 20 retained.
- New pending approval requests raise an in-app popup while Vitrin is open; closing the popup is not approval and the request stays pending.\n- Latest Python CI: 31 tests passed.\n- A Groq Free Plan setup screen with four explicit consent gates, masked key entry, Windows DPAPI encryption and a manually triggered connection test is implemented; no provider account is connected or authorized.
- A Windows portable build workflow has been added; this does not replace the required owner-machine smoke test.\n\n## Not yet operational
Autonomous AI execution (owner authorization and provider account setup pending), business research execution, browser task automation, Eitaa inbound reading/sending, external notifications, customer/order/project workflows, restore UI, crash-recovery workflow, scheduled backups, external alerts while the app is closed and unattended scheduling remain to be built and tested. Local operation cannot be 24/7 while the owner's PC is off or asleep. The prior Cloudflare Worker/PWA files are retained as legacy exploration, not the chosen runtime.

## Constraints
- Windows 10 64-bit; Python 3.14.10 is already installed.
- Zero budget: no paid API, hosting or service without prior owner approval.
- No Ollama/local LLM.
- Prompt library A-01..A-15/AUX is not the bot's runtime engine.
- No external message or publication without explicit approval of the exact destination, message and attachments.
- No payment/transfer automation in the initial release.
- Never store browser profiles, credentials, customer conversations or runtime state in Git.

## Development
Python >=3.11. Run tests with python -m pytest. The application itself is started by double-clicking start_vitrin.bat; routine operation does not require a terminal.
