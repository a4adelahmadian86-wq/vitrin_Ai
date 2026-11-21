# Integration feasibility and constraints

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
- The adapter now registers a profile named **Vitrin-AI** in Firefox's profile registry and launches it by name.
- It never reads cookies, passwords, tokens, or profile databases.
- The actual Windows machine test is still pending; path discovery, Firefox version, and interaction with an already-running Firefox instance must be confirmed on the owner's computer.

## Eitaa

- The public Eitaa developer documentation found for bot message sending points to the EitaaYar service/API. EitaaYar is explicitly excluded from this project's architecture.
- No verified, official, direct public Eitaa Web automation interface or supported direct API has been established in this review.
- The selected target remains Eitaa Web in the owner's Firefox profile. The current application only opens the visible site. Reading chats, identifying recipients, composing messages in the page, and sending are all unimplemented and untested.
- No Eitaa send action will be enabled unless a permitted, stable integration is verified and the exact-payload owner approval gate is enforced end-to-end.

Official documentation repository references:
- https://github.com/eitaa/Documentation/blob/main/docs/Develop/SendMassage.md
- https://github.com/eitaa/Documentation/blob/main/docs/QuickStart.mdx

## Zero-cost AI provider research

### Gemini Developer API — candidate only, not selected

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
