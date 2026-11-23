# Integration feasibility and constraints

> **Decision update (2026-11-22):** This document's Groq/API evaluation is historical only and is not an active implementation path. The owner requires a strictly zero-cost product and selected ChatGPT Web in the persistent Firefox profile. The current implementation uses a manual prompt/response handoff; all API clients and API-key storage were removed. See `docs/ARCHITECTURE.md` and `docs/RELEASE_NOTES_v0.3.9.md` for the active decision.


**Last reviewed:** 2026-11-21  
**Status:** research findings; no live account or platform integration has been tested.

## ChatGPT Web in the dedicated Firefox profile

- The owner can open ChatGPT Web in the dedicated Firefox profile and sign in directly.
- OpenAI's Terms of Use effective January 1, 2026 prohibit automatically or programmatically extracting data or Output from the Services. Therefore this project will not scrape ChatGPT pages, read private browser storage, extract session tokens, or automate copying model output into the local runtime.
- Until an explicitly permitted integration path is established, ChatGPT Web is a human-operated research and drafting surface only; it is not the bot's unattended inference API.
- The application must not imply that opening ChatGPT Web gives the local Python process an API connection.

Official references:
- https://openai.com/en-GB/policies/row-terms-of-use/ (effective 2026-01-01; see “What you cannot do”)
- https://firefox-source-docs.mozilla.org/browser/CommandLineParameters.html (documented profile and new-tab command-line options)

## Firefox profile

- Firefox officially supports creating a named profile with `-CreateProfile`, launching a named profile with `-P`, and opening a tab with `-new-tab`.
- The adapter now creates the dedicated **Vitrin-AI** profile through Firefox's supported `-CreateProfile` command when it is missing, then launches it by name. It never reuses the default/personal profile.
- It never reads cookies, passwords, tokens, or profile databases.
- Windows CI covers profile bootstrap logic with a mocked Firefox process. The actual owner's-machine test is still pending; Firefox version and routing to an already-running Firefox instance must be confirmed on the owner's computer.

## Eitaa

- The public Eitaa developer documentation found for bot message sending points to the EitaaYar service/API. EitaaYar is explicitly excluded from this project's architecture.
- No verified, official, direct public Eitaa Web automation interface or supported direct API has been established in this review.
- The selected target remains Eitaa Web in the owner's Firefox profile. The current application only opens the visible site. Reading chats, identifying recipients, composing messages in the page, and sending are all unimplemented and untested.
- No Eitaa send action will be enabled unless a permitted, stable integration is verified and the exact-payload owner approval gate is enforced end-to-end.

Official documentation repository references:
- https://github.com/eitaa/Documentation/blob/main/docs/Develop/SendMassage.md
- https://github.com/eitaa/Documentation/blob/main/docs/QuickStart.mdx

## GroqCloud Free Plan — historical candidate, rejected by the owner

Groq's official documentation currently exposes a Free Plan Limits view and a Developer plan. The Free plan is quota-limited; exact limits are account/model-specific and may change. Current documentation lists model families including `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, and `qwen/qwen3.8-27b`. The OpenAI-compatible chat-completions API is technically suitable for a local Python adapter.

Data handling:
- Groq says inference inputs/outputs are not retained by default, except for reliability/abuse monitoring and features that require storage.
- Groq documents Zero Data Retention (ZDR) as available to all customers through Data Controls. If enabled, it disables retention for reliability/abuse monitoring.
- Groq states its customer-data storage location is Google Cloud Platform buckets in the United States. ZDR does not mean the request is processed locally; the model inference still runs on Groq infrastructure.
- Groq says customer inputs/outputs are not used to train models unless explicitly authorized.
- The current Services Agreement is for developers, businesses and enterprise organizations, and permits integration into a Customer Application. It is not a consumer service.

Cost:
- A Free plan exists. Upgrading to the Developer plan requires a valid payment method and changes the account to usage-based billing.
- The local adapter is deliberately disabled by default and requires separate owner confirmations: authorization to use Groq, confirmation the account remains on Free, confirmation ZDR is enabled, and acceptance of U.S. processing.
- The code never upgrades the account, configures billing, or falls back to a paid provider. However, it cannot remotely verify the account's billing tier; if the owner later upgrades the Groq account, requests to the same API may become billable. The owner must not add a payment method or upgrade if the zero-budget constraint remains.
- A 429/rate-limit response fails closed. The app does not retry via a paid plan or another provider.

Privacy decision:
- Until the owner explicitly accepts U.S. processing and the provider terms, no data is sent.
- Even with ZDR, customer PII and confidential information should be minimized or redacted; no raw customer conversation should be sent in the initial pilot.
- Groq is a candidate for public research, anonymized tasks and draft generation only after approval and Persian quality benchmarking. It is not yet selected as the production brain.

Official references:
- https://console.groq.com/docs/rate-limits
- https://console.groq.com/docs/your-data
- https://console.groq.com/docs/legal/services-agreement
- https://console.groq.com/docs/billing-faqs
- https://console.groq.com/docs/models

## Local implementation status

- Added a standard-library OpenAI-compatible Groq client with a fixed endpoint and limited model allowlist.
- Added Windows DPAPI encryption for the API key under the local user's profile; plaintext keys are not written to Git or chat.
- The adapter is disabled unless all four owner confirmations and a local API key are present. The desktop UI now exposes these consent controls, the Groq Console launcher, masked key entry, DPAPI storage, and a manually-triggered test request.
- The adapter has mock-based tests only; live Persian quality, rate limits, account eligibility and ZDR configuration remain untested.
- The first bounded internal mission executor is wired to this adapter. Once the owner completes all four consent controls, stores a key locally, and passes the connection test, newly submitted missions can produce local Markdown deliverables in a background worker.
- This is not a multi-agent or general business-automation system. The executor reads hash-verified text/structured-text and DOCX attachments; unsupported formats fail closed. It has no browser, Eitaa, outbound messaging, publication, payment or irreversible-action tools.
- No provider account has been created or connected, and no live API request has been made in this development session; local setup and a live Persian-quality benchmark remain pending.

## Zero-cost AI provider research

### Gemini Developer API — lower-priority candidate, not selected

Google's current official pricing page states that its Free tier provides free input/output tokens for limited models, but submitted content may be used to improve Google's products. The Paid tier has higher limits and states content is not used to improve products. Therefore:
- This is not equivalent to a privacy-preserving or production-grade free tier.
- Do not send customer personal data, confidential business information, credentials, or private conversations to the Free tier.
- The free tier must be treated as quota-limited and subject to change; no reliability/SLA is implied.
- The application must hard-stop at zero spend and must never upgrade, attach billing, or make paid requests automatically.
- Before using this provider, the owner must explicitly authorize the provider, its data-use terms, and a one-time account/API-key setup. No key should be pasted into chat; setup must happen inside the local app.
- Google publishes a supported-regions list. Azerbaijan is listed; Iran is not listed in the current page. Account eligibility and local access must be checked directly at setup time rather than inferred from the owner's physical location.

Official references:
- https://ai.google.dev/gemini-api/docs/pricing
- https://ai.google.dev/gemini-api/docs/available-regions
- https://ai.google.dev/gemini-api/docs/terms

### Cerebras Inference — not selected

Cerebras advertises a developer/free tier for exploration, while its current pricing page distinguishes this from production workloads and lists paid per-token usage beyond any trial credits. It is not selected as a dependable zero-cost production runtime.

Official reference:
- https://www.cerebras.ai/pricing

## Notification channel

- The local app persists pending approvals and polls for new requests every second while its desktop UI is open; a new request opens a non-modal popup with exact destination, message and attachment hashes. Closing the popup is not approval.
- If the app is closed or the PC is off/asleep, this in-app popup cannot reach the owner.
- No independent push-notification channel has been verified or authorized. The in-app popup is not equivalent to a guaranteed immediate notification while the app is closed.
- This gap must be resolved before claiming that approval requests will reach the owner immediately regardless of when they open Vitrin.

## Current integration status

| Capability | Status |
|---|---|
| Open named Firefox profile | Implemented; Windows test pending |
| Open ChatGPT Web visibly | Implemented; human-operated only |
| Programmatically extract ChatGPT output | Prohibited by current Terms; not implemented |
| Open Eitaa Web visibly | Implemented; Windows test pending |
| Read Eitaa conversations | Not implemented / unverified |
| Send Eitaa messages | Disabled / not implemented |
| Zero-cost AI API | Candidate research only; owner authorization and account setup required |
| Immediate notification outside the app | Not implemented / no channel selected |
