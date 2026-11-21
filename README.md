# Vitrin AI — local business operations system

## Mission
The product is intended to help build and operate the Vitrin business defined in «سند جامع شناخت مسئله و نیاز». It is not merely a chatbot or content scheduler: its target capabilities include market research, brand/content production and QA, audience and lead operations, approved services/products, order assessment, project delivery, customer communication, analytics and reliable operation.

The problem/needs document is the business source of truth. Vitrin remains independent from Farast for now.

## Owner experience
The target product is a Persian RTL Windows desktop application. Routine use happens inside Vitrin; the owner should not need CMD, PowerShell, Python commands, GitHub, Notion, a database console or provider dashboards.

The application uses the user's existing Firefox installation and its native profile registry (`profiles.ini`). The owner can open Firefox Profile Manager, create or select a profile (recommended name: **Vitrin-AI**), and register that choice in Vitrin. Vitrin does not install another Firefox copy or silently create an unregistered profile. The selected profile is persisted locally and reused. Eitaa is accessed through Eitaa Web (https://web.eitaa.com/), not EitaaYar. ChatGPT Web and (if later approved) Groq Console open in the selected profile. The application does not read cookies, passwords, tokens or private browser storage.

## Current local foundation
- Portable Windows desktop app: extract the ZIP and double-click `Vitrin/Vitrin.exe`.
- Persian desktop shell with dashboard, tasks, approvals, workflow, AI-provider setup and browser connections.
- Local SQLite persistence under `%LOCALAPPDATA%\VitrinAI`, outside the repository.
- Native 15-stage S01–S15 workflow state engine with dependency and evidence gates, mapped to the approved W/A workflow and specialist acceptance criteria.\n- Local business record layer for market evidence, customer segments, candidate services, capability tests, leads, orders, proposals, projects/tasks, content drafts, QA reports and KPI snapshots.\n- Initial business-operations workspace for recording market evidence, segments, candidate offers, leads and content drafts; capability and order gates prevent untested offers from qualifying orders.
- Exact-message approval records; editing creates a new pending request.
- In-app approval popup while Vitrin is open; closing it is not approval and the request remains pending.
- Attachment payloads bind to SHA-256 hashes of file bytes and can be re-verified before a future send.
- Verified SQLite backup snapshots are created manually or on normal exit; latest 20 are retained.
- Firefox profile discovery, native Profile Manager launch, owner-selected profile persistence, and launcher for Eitaa Web and ChatGPT Web.
- Groq Free Plan setup screen is present but disabled until the owner authorizes the provider, confirms Free tier, enables ZDR, accepts U.S. processing, and stores an API key locally using Windows DPAPI.
- No outbound Eitaa messages are sent.

## Verified engineering status
- Latest verified Linux CI (run 44931421292): 45 passed, 2 skipped.
- Latest verified Windows test run (run 44931421148): 47 passed.
- Windows portable package built successfully.
- These checks do not replace the required owner-machine smoke test for the actual Firefox profile, account sessions, and GUI behavior.

## Not yet operational
Autonomous AI task execution, business research execution, browser task automation, Eitaa inbound reading/sending, external notifications while the app is closed, autonomous customer/order/project execution, crash recovery, scheduled backups and unattended scheduling remain to be built and tested. Local operation stops when the PC is off or asleep; it cannot meet a 24/7 requirement in that state. The prior Cloudflare Worker/PWA files are retained as legacy exploration, not the chosen runtime.

## Constraints
- Windows 10 64-bit; Python 3.14.10 is already installed.
- Zero budget: no paid API, hosting or service without prior owner approval.
- No Ollama/local LLM.
- Prompt library A-01..A-15/AUX is not the bot's runtime engine.
- No external message or publication without explicit approval of the exact destination, message and attachments.
- No payment/transfer automation in the initial release.
- Never store browser profiles, credentials, customer conversations or runtime state in Git.

## Development
Python >=3.11. Run tests with `python -m pytest`. The source launcher is `start_vitrin.bat`; routine owner use is through the portable desktop app, not a terminal.

## Reference documents
The mirrored project source documents are maintained in [docs/reference](docs/reference/README.md):
- [Problem and needs](docs/reference/شناخت-مسئله.md)\n- [Approved specialist workflow and AI execution blueprint](docs/reference/سند-ورک‌فلوی-متخصص-و-نقشه-اجرای-هوشمند.md)\n- [W01 project baseline](docs/reference/W01_Project_Baseline.md)
- [W02 market research](docs/reference/W02_Market_Research.md)
- [W02 evidence dataset](docs/reference/W02_Market_Evidence.csv)
- [Workflow stage crosswalk](docs/reference/WORKFLOW_STAGE_CROSSWALK.md)
- [Execution prompt library (archive only)](docs/reference/Vitrin_Complete_Execution_Prompt_Library.md)

The final approved specialist workflow was recovered from the project Library and is now versioned in GitHub. The separate architect prompt/template is retained as a distinct reference.
