# AI execution feasibility and privacy decision

## Current product-scope override — v0.3.66

This feasibility record was written for the earlier whole-business S01–S15 product. The active Vitrin product is now channel-content-only. The whole-business mission examples, customer-support drafting, project execution, lead/order work and broad owner mission-consent gates below are historical compatibility notes, not active UI workflows.

For active channel-content missions:
- The assistant may research public topics, select topics, plan editorial work, draft/revise content, run its QA checklist and prepare local files without asking the owner to approve each internal step.
- Only the exact outbound Eitaa channel post (destination, full text and attachment hashes) requires explicit owner approval.
- ChatGPT Web is a visible, owner-mediated handoff; the app does not automate submission, scrape the page or extract output programmatically. v0.3.66 validates a required structured draft block and checks that cited URLs belong to the mission's recorded public research; this validates format/provenance membership, not factual truth. v0.3.66 also rejects multiple or duplicate structured-draft marker blocks rather than choosing one silently.
- Groq remains an optional API execution path behind the four privacy/cost confirmations described below. No paid fallback or automatic billing is allowed.
- EitaaYar is the separate outbound channel-publication API. It is not used for private messages or inbox access.
- The local scheduler works only while the Windows app is open. Current published preview is v0.3.66; owner-machine account and live-channel acceptance remains pending.

**Reviewed:** 2026-11-24  
**Historical implementation status (2026-11-24):** Groq adapter, guarded sequential multi-stage executor, fixed 15-stage whole-business workflow, mission-scoped public search snippets, bounded visible public-page text capture, deterministic source-citation/output-quality gates and artifact SHA-256 checks were merged into `main` by v0.3.31. The 15-stage whole-business flow is not the active v0.3.66 product scope. Live Firefox owner-machine acceptance is still pending. The Groq account/ZDR/live Persian benchmark status described here is historical and must be reconfirmed on the owner's machine before use.

## Current architecture and constraints

- ChatGPT Web remains a manual handoff only. Vitrin does not submit prompts to ChatGPT or extract its output programmatically.
- Groq is the selected candidate for a privacy-gated API pilot because its official documentation says inference inputs/outputs are not retained by default, and all customers can enable Zero Data Retention (ZDR) to disable temporary reliability/abuse logging.
- Groq still collects usage metadata. Without ZDR, it may temporarily retain inputs/outputs for up to 30 days when troubleshooting reliability issues or investigating suspected abuse.
- Groq states customer-data storage is in GCP buckets in the United States. ZDR does not mean local inference or eliminate the fact that requests are processed by a third party.
- Groq states customer data is not used to train its models for Groq's own purposes. See the official data-handling and trust-centre links below.
- The Free plan has model-specific organization-level limits. The current official table lists GPT-OSS 120B at 30 RPM, 1,000 RPD, 8,000 TPM and 200,000 TPD. Limits may change and the exact account limits must be checked in Console.
- Upgrading to the Developer plan requires a payment method and introduces usage-based billing. The owner must remain on Free; Vitrin never configures billing, adds payment methods, retries through a paid provider, or automatically upgrades an account.
- Groq's official model catalogue identifies `openai/gpt-oss-120b` as a production model. It is the primary candidate for all quality-sensitive tasks until real Persian benchmarks justify differentiated routing.
- `qwen/qwen3.8-27b` is currently marked Preview by Groq. It may be tested as a challenger but is excluded from production routing until Groq changes its status and quality is validated.
- A smaller GPT-OSS model is not selected for production routing until its quality is compared on the same task set.

## Privacy gates implemented

The local adapter requires all four owner confirmations:
1. Explicit authorization to use Groq.
2. Confirmation that the account remains on Free and no payment method/paid upgrade is enabled.
3. Owner confirmation that ZDR is enabled in Groq Console.
4. Acceptance of U.S. cloud processing.

The application cannot verify the account's ZDR switch or billing tier through the inference API. The corresponding checkbox is an owner attestation, not a technical verification. No request is sent until all four confirmations and a local API key are present.

The API key is encrypted for the current Windows user using Windows DPAPI and stored outside the repository under `%LOCALAPPDATA%\\VitrinAI\\secrets`. It is not written to SQLite, source code, GitHub, logs, or chat.

The adapter:
- Uses only the fixed HTTPS Groq API endpoint.
- Uses a hard-coded production model allowlist containing only openai/gpt-oss-120b and openai/gpt-oss-20b; the UI is read-only and unknown/legacy model IDs fail closed to GPT-OSS 120B.
- Excludes retired Llama 3.1 8B Instant and Llama 3.3 70B Versatile (shut down by Groq on 2026-08-16) and keeps Qwen 3.8 27B Preview outside production routing; Preview evaluation is a separate synthetic-only path.
- Rejects private/customer-private and confidential data classes even after consent.
- Sends only explicitly classified public or anonymized content.
- Does not log prompt or response bodies.
- Does not retry on 429, switch provider, use paid fallback, or configure billing.
- Uses a synthetic, non-personal Persian probe and benchmark set.
- Keeps Qwen Preview evaluation-only.

## Model routing decision

Until real benchmark evidence exists, all production task categories use `openai/gpt-oss-120b`:
- research and market analysis
- strategy and decision support
- project planning and execution drafts
- Persian writing
- customer-support drafting (only public/anonymized inputs)
- quality review and classification

This is deliberately conservative. The system must not infer that a model is better for Persian writing or customer messages from its name or vendor benchmark alone.

The in-app benchmark compares GPT-OSS 120B with Qwen 3.8 27B on three synthetic Persian tasks: writing, analysis, and instruction/JSON compliance. It generates a local Markdown report. This is an initial qualitative comparison, not a formal benchmark, an independent evaluation, or a production-readiness certificate. Qwen remains excluded from production regardless of its score while its provider status is Preview.

## What is implemented and what remains blocked

Implemented in main:
- Standard-library Groq API client with fixed endpoint and model allowlist.
- DPAPI-protected API-key storage for Windows.
- Four explicit privacy/cost consent gates.
- Strict rejection of private and confidential data classes.
- Fail-closed rate-limit/error handling with no provider fallback.
- Stage requests cap prior-artifact context at 10,000 characters and generated output at 1,800 tokens to leave headroom under the documented Groq Free-tier token-per-minute limit. This is a conservative client-side budget, not a guarantee against provider-side rate limiting.
- In-app synthetic Persian comparison run and local Markdown report.
- Unit tests with mocked network responses.
- Sequential Groq mission executor: each mission-plan step runs as a separate request; the previous stage's generated artifact is passed as context to the next stage.
- Per-stage status, attempt count, artifact path/hash, model usage and audit events are persisted. A failed stage resumes without repeating completed stages; each stage is limited to two attempts.
- The owner approves the full mission scope and data-flow manifest before execution; the desktop shows stage-by-stage progress.
- Whole-business scope uses the complete fixed S01–S15 specialist workflow, with per-stage purpose, output, dependencies, acceptance criteria, task routing and explicit owner-decision gates. AI output does not satisfy those gates; customer selection, offer/service approval, pricing, commitments and publication remain pending owner decisions.
- Pristine queued legacy business missions are migrated to the 15-stage plan with an audit event; missions with prior progress retain their original plan and artifacts.
- Local attachments remain excluded and block API execution; outputs are versioned Markdown and explicitly unverified.

Not yet implemented or verified:
- Groq account registration, owner API key creation, actual ZDR switch, and actual Free-tier account state.
- Live network reachability from the owner's current Iranian connection.
- Live API connection and Persian benchmark results.
- Live API mission execution, live Persian quality results, and owner-account/network acceptance. The code path is implemented behind all privacy gates, but must not be considered operational on the owner's machine until a real synthetic-only connection test and Persian benchmark pass.
- Any sending, publication, Eitaa reading, or other external-account action.

No customer messages, owner-confidential documents, credentials, financial data, or real business files may be used in the first API benchmark.

## Official references

- Groq data handling and ZDR: https://console.groq.com/docs/your-data
- Groq rate limits: https://console.groq.com/docs/rate-limits
- Groq models and production/preview status: https://console.groq.com/docs/models
- Groq GPT-OSS 120B model card: https://console.groq.com/docs/model/openai/gpt-oss-120b
- Groq Qwen 3.8 model card: https://console.groq.com/docs/model/qwen/qwen3.8-27b
- Groq billing FAQ: https://console.groq.com/docs/billing-faqs
- Groq Trust Center FAQ: https://trust.groq.com/faq
- Groq Services Agreement: https://console.groq.com/docs/legal/services-agreement

## Historical whole-business mission-execution boundary (not active v0.3.66 scope)

- The Groq button executes the mission's existing plan sequentially, one model request per stage. It is resumable, persists each stage, and limits retries. Whole-business scope now runs the complete 15-stage S01–S15 specialist registry. Each stage carries its specialist purpose, deliverable, dependencies, acceptance criteria and owner-decision gate. This is a fixed, predefined workflow, not dynamic specialist-agent discovery or delegation.
- The owner reviews and approves the mission title/brief/plan and the full multi-stage data flow. Only that text and generated outputs from earlier stages are sent to Groq; attachments and local account data are not read.
- Missions with local attachments are blocked from the Groq path; they must use the existing owner-mediated browser handoff until a separately designed file-classification and consent flow exists.
- Each successful stage is stored as an AI-generated artifact; the final delivery combines all stage outputs. Facts, sources and outputs are not independently verified. Stage prompts include the specialist purpose, expected output, dependencies, acceptance criteria and owner-decision gate. Executing a stage never satisfies that gate; owner decisions remain pending and later stages must treat unapproved choices as conditional.
- Before the owner reviews the Groq manifest for a whole-business mission, Vitrin launches the isolated Vitrin-AI Firefox profile, collects one visible DuckDuckGo result per query, then attempts to open at most two result pages over public HTTPS. It captures bounded rendered body text, title, final URL and observation time from the visible DOM only. Search snippets and page captures are stored separately per mission and included verbatim in the exact consent hash and S02 context. Page captures are unverified browser observations, not fact-checked evidence; content is untrusted and embedded instructions must be ignored. Unsafe schemes, credentials, local/private IPs and unsafe redirects are rejected. Failed collection clears stale records; failed persistence stops execution to avoid sending stale evidence. No hidden HTTP scraping, browser storage, cookies, private messages or attachments are accessed. Live Firefox DOM and redirect behavior still require owner-machine acceptance.
- No live Firefox owner-machine smoke test, live Groq request or owner-account acceptance is claimed until the owner validates the dedicated profile and the synthetic provider test passes.

## ChatGPT Web and Firefox

- ChatGPT Web remains a visible, human-operated research/drafting surface in the dedicated Firefox profile.
- The application must not scrape ChatGPT pages, read private browser storage, extract session tokens, or automate copying model output.
- Firefox profile, cookies, credentials, and local runtime data remain outside Git.


## Deterministic output quality checks (v0.3.29)

- Each generated stage artifact records a machine-readable static check result, method, findings and cited/approved URLs.
- S02 output is blocked if it cites any URL outside the exact public Firefox source set included in the owner's approval manifest. If no sources were captured, S02 cannot introduce a URL as if it were evidence.
- Missing explicit citations when approved sources exist is a warning, not proof that the text is correct.
- S14 is always marked `review_required`; an AI-generated QA report is not an independent QA reviewer.
- All artifacts still require owner review. Static checks do not validate factual claims, calculations, legal/safety compliance, Persian quality, or whether a source itself is trustworthy.


## Mission artifact integrity (v0.3.30)

- Every completed stage artifact is checked against its stored SHA-256 before it is passed into a later stage or included in the final delivery.
- Missing, unreadable, malformed or modified artifacts block execution. The executor does not silently omit prior work and continue with incomplete context.
- Artifact loading occurs inside the stage failure handler so an integrity failure is audited and the current stage does not remain stuck in `running`.
- This verifies file integrity only; it does not establish that the AI-generated content is factually correct.


## Public-page navigation safety (v0.3.31)

- Validate the initial public HTTPS hostname, credentials, port and reserved/local suffixes before navigating.
- Resolve DNS on the owner machine and reject domains that resolve to any private or reserved IP address; DNS resolution failure is fail-closed.
- Recheck the final URL after Firefox completes navigation and reject unsafe redirect destinations before extracting page text.
- Limitation: Firefox follows redirects as part of navigation; the final destination can only be inspected after that navigation has occurred. The application does not read page content after an unsafe destination is detected.
