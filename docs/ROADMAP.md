## Current release — 2026-12-12

- PR [#154](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/154) merged as `f08e1d447bb186f2393da6a1d16dd0320189bc16`: first-run consent gates automatic ChatGPT Web submission; public research is now performed through a fixed DNS-pinned HTTPS search endpoint rather than Firefox; the existing default Firefox profile is reused for Eitaa and ChatGPT Web when no explicit profile is saved; selected-profile launch failures stop safely before AI dispatch.
- Package version advanced to `0.3.69`. Windows branch verification: 555 passed / 1 skipped; one-file PyInstaller build and 15-second startup smoke succeeded on PR head `9111fd131ccf060700d6c3ecf7a16fda14026ade`.
- v0.3.69 is a Preview. Live authenticated ChatGPT DOM compatibility, owner-machine UI responsiveness, EitaaYar permissions, media upload and actual channel delivery remain unverified and must not be described as completed.
- The CI workflow now cancels superseded runs per ref to conserve Actions capacity.

# Current owner-approved scope override — 2026-12-05

The earlier M0–M7 roadmap below is retained as historical planning context. It is **not** authorization to continue business/project-management, lead, order, customer-inbox, or personal-message features. The active product is the channel-content assistant only.

## Active scope
- Research and analyze public channel context and public topic sources.
- Discover and prioritize topics for the channel using its saved audience, voice, content pillars, prohibited topics and CTA.
- Draft, revise, version, attach media to, and quality-review channel content.
- Maintain the editorial calendar and publication queue.
- Publish to the owner's explicitly confirmed Eitaa channel through the separately configured EitaaYar API only after exact content/destination/media approval.
- Keep all private inbox, personal messaging, project intake, lead/order management and customer follow-up workflows out of the owner-facing product.

## Engineering hardening merged — 2026-12-12

- [PR #143](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/143) merged: bounded classic-PDF cross-reference revision-chain and trailer validation. Unsupported xref streams and hybrid references are rejected rather than partially accepted.
- [PR #147](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/147) merged: strict validation of public Eitaa channel identity, post paths and API-returned channel usernames; non-canonical whitespace and malformed identifiers are rejected.
- [PR #149](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/149) merged: AI-preflighted drafts proceed to the final owner decision; manual drafts retain the full QA requirement. The final approval is bound to the exact draft and attachment metadata, and scheduled dispatch fails closed without owner approval.
- [PR #150](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/150) merged: real newline separators restored in mission, market-evidence and review text.

These changes passed their branch CI and Windows test/build workflows where applicable. The current main-branch verification and release state is recorded below; successful CI/build checks do not prove live EitaaYar upload or publication. The v0.3.67 prerelease is published after successful Linux CI, Windows tests, one-file packaging and a 15-second packaged-startup smoke test. Live EitaaYar bot permission, media upload and channel delivery remain unverified.

## Verified source state

- Latest published preview source and package version: `0.3.67`, tag `v0.3.67`, release commit `5d3faa55b025f542155dcbf0fb2c92e71b32d23c` ([release](https://github.com/a4adelahmadian86-wq/vitrin_Ai/releases/tag/v0.3.67)).
- Published Windows asset: [Vitrin.exe v0.3.67](https://github.com/a4adelahmadian86-wq/vitrin_Ai/releases/download/v0.3.67/Vitrin.exe), 21,535,693 bytes; SHA-256 `f537bf59587ba2bf46e5fcab141b38f6dddb403553f78de64e1b73a566b60a88`.
- Verification on the exact release commit: Linux CI 522 passed / 3 skipped (run [48944297957](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/48944297957)); Windows tests 524 passed / 1 skipped, PyInstaller one-file packaging and 15-second startup smoke test succeeded (run [48944297971](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/48944297971)). These are repository CI/build results, not proof of live Eitaa delivery.
- Earlier full CI/build checkpoint after PRs [#88](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/88), [#89](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/89), and [#90](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/90): `7762749f9f4b0450dae1216ed94de13ea19dcc55`. The package version remains `0.3.66`; these fixes are on `main` but have not been published as a new versioned release.
- Most recent full application verification covers the exact tree merged as main commit `1b967485c9033e22e7548a5ed7530808d6648862` (PR head `ea9ecc1faaf58fdf98befd7a7792aa73f4fb3cb5`): Linux CI 357 passed / 3 skipped (run [47514743348](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47514743348)); Windows tests 359 passed / 1 skipped, PyInstaller one-file packaging and the 15-second startup smoke test succeeded (run [47514743312](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47514743312)). No EXE artifact or versioned Release was created. Package version remains `0.3.66`. These repository checks do not prove the owner's live Eitaa permissions or delivery.
- The Groq mission prompt and manual ChatGPT Web handoff now both place the single structured-draft contract on real prompt lines; each route has regression coverage for marker and newline formatting.
- Channel media intake and EitaaYar upload now identify JPG/JPEG, PNG, WEBP, GIF, MP4 and PDF from file signatures and reject extension/content mismatches. Stored-asset verification also checks signature against the recorded MIME type. This is signature/type validation only, not full decoding or malware scanning.
- Media files are still selected and attached by the owner in the desktop content library. The current app does not generate image/video files autonomously; do not describe the manual file picker or signature validation as AI media generation.
- Channel drafts now keep a separate visual brief (not part of the publishable post body), preserve it in revision history, and let the owner copy it for manual generation in a chosen free tool. No image/video file is generated or uploaded by this handoff.
- PR [#93](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/93) rechecks the exact approved SHA-256 against the bytes read for both immediate and scheduled uploads. PR [#105](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/105) adds a regression guard that every desktop upload callsite passes the approved snapshot hash. The adapter uses `sendFile` with multipart `file`/`caption`, as described in the detailed upload section of the [official EitaaYar API PDF](https://eitaayar.ir/assets/download/API_eitaayar.ir.pdf). The PDF's method index instead lists `sendDocument`; PR [#101](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/101) surfaces this unresolved discrepancy in settings and before media approval. No live account upload has verified either route. Altered file bytes are blocked before network I/O; ambiguous sends are never automatically retried and no fallback method is attempted.
- PR [#94](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/94) adds an owner-invoked Windows-default-app preview from immediate and scheduled approval windows. File size, SHA-256 and supported media signature are checked before opening. This is an external preview, not an embedded player or malware scan.
- PR [#100](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/100) adds verified media opening directly from the content library. The preview action checks the approved file size, SHA-256, supported media signature and recorded MIME metadata before opening in the Windows default app; it remains an external preview, not an embedded player or malware scan.
- PR [#118](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/118) adds embedded previews for verified JPG/JPEG, PNG, WEBP and GIF images using Pillow 13. The UI decodes the exact hash-verified bytes, caps decoded dimensions at 12 megapixels, and displays only the first frame for animated GIF/WEBP. MP4 and PDF continue to open in the Windows default application; no embedded video player, PDF renderer, malware scanner or AI media generation is claimed.
- Channel-content draft prompts now require a structured, copy-ready manual media brief when an image/video adds value: media type, suggested ratio/dimensions, generation prompt, composition, Persian overlay text, safe area, alt text and video scene/motion/subtitle guidance. The brief must not invent metrics, customer proof, logos or copyrighted styles. This is a preparation handoff only; Vitrin still does not generate image/video files automatically.
- Media intake, local asset verification and the EitaaYar upload preflight fully decode every frame of JPG/JPEG, PNG, WEBP and GIF within a 12-megapixel per-frame, 120-frame and 60-megapixel aggregate budget. Corrupt images with plausible file headers are rejected before storage or network upload. MP4/PDF remain signature-checked only; this is not malware scanning, semantic media-rights review, or AI media generation.
- PR [#101](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/101) surfaces the official PDF's `sendDocument`/`sendFile` naming conflict in settings and before media approval. The adapter follows the detailed `sendFile` section, but no live account upload has verified that endpoint; `getMe` and public-channel checks do not establish upload permission or file-method compatibility.
- PR [#102](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/102) adds multipart adapter regression coverage for JPG, JPEG, PNG, WEBP, GIF, MP4 and PDF, asserting each MIME header, exact file bytes, caption and approved SHA-256; it also covers malformed preview manifests.
- PR [#106](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/106) distinguishes local media preflight failures (missing/changed/unreadable file, invalid caption, size or signature) from ambiguous network/response failures. Immediate sends are reported as not sent; scheduled sends become failed rather than ambiguous. Neither path retries automatically.
- PR [#109](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/109) adds a publication gate for common explicit hypothetical/fabricated sample markers in post text or visual brief. The approved disclosure must appear in the public post body before QA, scheduling, immediate approval or scheduled dispatch; legacy QA-passed records are rechecked. This is marker-based validation, not semantic detection of every possible hypothetical claim.
- PR [#110](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/110) classifies invalid tokens, channel destinations, message arguments and unsupported methods as local preflight errors. Only transport and post-request response failures remain ambiguous; automatic retry remains disabled.
- PR [#112](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/112) streams mission-attachment copying and SHA-256 calculation, streams ChatGPT Web handoff verification, and bounds text/DOCX extraction (2 MiB text and DOCX XML, 20 MiB DOCX archive, 10 MiB total uncompressed archive content, 256 ZIP entries). No database schema or attachment-manifest format changed; oversized or unsupported files fail closed with a readable error.
- PR [#117](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/117) fails closed when text/DOCX attachment extraction exceeds 40,000 characters per file or 100,000 characters total; it no longer silently truncates a source document. The final handoff rechecks file hash and size before extraction.
- PR [#119](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/119) validates the final browser URL after DuckDuckGo public-search navigation and refuses to read result DOM after a redirect outside the exact HTTPS html.duckduckgo.com/html/ endpoint. This does not pin DNS answers or verify search-result truth.
- PR [#120](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/120) blocks S02 research output when approved source URLs were provided but the model returns no explicit URL citation. This requires at least one citation; it does not semantically prove that every claim is supported, and owner review remains mandatory.
- The S02 claim-evidence ledger requires each listed claim to map to a registered URL and an exact excerpt from its captured page or search snippet; snippets cannot be labeled direct observations. This is provenance/quote traceability only, not semantic entailment or proof that the excerpt supports the claim. The model can still omit a claim from its ledger. PR #128 adds a best-effort second-model scan of all bounded captured page text for material factual claims missing from the ledger; an exact, page-backed omission blocks S02. This reduces omission risk but cannot guarantee exhaustive extraction or verify the truth of a source. PR #126 adds a second-model review of each ledgered factual claim against captured page context, but this is model-assisted entailment review rather than independent fact verification. The S02 response is restricted to the ledger JSON alone: untracked prose outside the markers is blocked, empty claim lists require an explicit limitation, and inferences require captured page text rather than search snippets. This reduces uncited narrative but still cannot prove semantic support or guarantee exhaustive claim extraction. The ledger-only gate also applies when no public source was captured, so missing-data explanations must be stored as limitations rather than free prose. A second, alternate allowlisted production model now reviews every direct-observation/inference claim against captured page context; unsupported or uncertain verdicts block S02. This is model-assisted entailment review, not proof, source-truth verification or an independent fact check; owner review remains mandatory. It uses one Groq free-tier request whenever captured page text is available, including a coverage scan when the ledger contains only unverified leads; if there are no captured pages and no factual claims, the second request is skipped. There is no paid fallback. The final channel-draft prompt now treats unverified leads only as topic hints and limits factual copy/source URLs to claims that passed the second-model review; if none pass, it requires a general post without external factual claims. The local Groq-result importer rechecks the hash-verified S02 ledger and semantic-review counts, rejects draft source URLs that belong only to unverified leads, and records only reviewed factual source URLs on the imported draft. Manual ChatGPT Web handoff now also requires a structured claim ledger with exact registered-source excerpts, a page-coverage/claim self-review block, and a final-post/media-brief assertion self-review block; deterministic checks reject missing blocks, unregistered URLs, absent quotes, unsupported/uncertain model verdicts and unmapped final assertions. This is same-model self-review, not an independent or alternate-model check, and owner review remains mandatory. The reviewer model, token usage and structured findings are also retained in the failed-stage event when a verdict blocks the stage. PR #129 adds a second-model audit of the final Groq channel post: each reported factual assertion must map to a reviewed direct_observation/inference claim and its source URL must be listed; unsupported or unmapped assertions block the final stage. The exact captured-page snapshot is SHA-256 bound from S02 through final review and rechecked before library import. This is still model-assisted and cannot guarantee the reviewer extracted every assertion. It adds one additional Groq free-tier request per final Groq draft, with no paid fallback. Manual ChatGPT Web drafts remain owner-mediated and do not receive this second-model final-copy audit.
- PR [#95](https://github.com/a4adelahmadian86-wq/vitrin_Ai/pull/95) refreshes the visible QA state and timestamp after adding/removing media without reloading or discarding unsaved editor text.
- The v0.3.65 one-click content cycle reads a bounded public-channel snapshot (when a public username is configured), summarizes observed view counts and lexical content-pillar coverage, gathers bounded public research, and prepares one structured draft for owner review. If public-channel reading fails or no username is configured, the mission continues with explicit missing-evidence limitations rather than inventing channel analytics.
- The v0.3.66 draft importer requires exactly one opening and one closing structured-draft marker. Multiple blocks, duplicate markers and incomplete/reversed markers are rejected; an invalid response is not imported and the mission remains available for correction.
- ChatGPT Web remains a manual owner-mediated workflow: the owner submits the prepared prompt and returns the response. The final JSON draft is accepted only when its structure, artifact integrity, source membership, exact evidence quotes, research self-review and final-post/media-brief self-review pass validation. These review blocks are produced by the same web model and are not independent verification; owner review remains mandatory.
- Topic-pillar grouping is lexical/keyword-based, not semantic classification. Public post snapshots are bounded and may not represent the full archive; unknown view counts are not treated as zero.
- The active desktop scope is channel content, channel management, content marketing and market research only. Legacy business/project and private-message records are retained for data preservation but excluded from active UI execution and AI dispatch.
- Firefox profile choice is restored from the local setting at startup. A selected existing profile is reused across restarts; if a saved custom profile disappears, Vitrin stops and asks for a new selection rather than silently creating or switching profiles. The dedicated `Vitrin-AI` profile is created only when that is the selected/default profile.
- The default channel profile uses owner-approved Iran-market audience, informal/educational expert voice, the exact disclosure phrase for hypothetical samples, and the approved customer-acquisition formats (result showcase, problem→AI solution, free sample, traditional-vs-AI comparison). CTA remains blank because no default CTA wording was approved; a fixed character is preferred but its design is not specified and is not invented.
- Groq production model selection is restricted to GPT-OSS 120B and GPT-OSS 20B. Retired Llama 3.1/3.3 models and Preview models are excluded; unknown or legacy model IDs fall back to GPT-OSS 120B.
- EitaaYar connection status distinguishes missing token, saved destination, no-send verification, and the still-unverified bot admin permission. The no-send result is bound to the exact token SHA-256 fingerprint and settings revision; stale asynchronous results cannot restore a previous verification. Immediate send, schedule creation and scheduled dispatch enforce the same token-bound check. Live authenticated delivery and public visibility on the owner's actual channel remain unverified.
- Media publication checks the returned caption against the approved caption when the API includes it; a mismatch is marked ambiguous and is never automatically retried.
- Scheduled publication creation is blocked until the saved EitaaYar token, configured public channel and successful no-send channel verification all match.
- Eitaa and ChatGPT Web navigation reuse Firefox only after the running session reports the exact selected profile path. A different profile is refused. Public research does not use Firefox; it uses the fixed pinned-HTTPS search path.
- The app and local publication calendar require the owner's Windows machine to remain running and online at the scheduled time. A local timer is not an always-on cloud scheduler.
- Local scheduled wall-clock times are resolved with the operating system's target-date timezone rules; nonexistent spring-forward times and ambiguous fall-back times are rejected.

## Remaining acceptance gates
1. [x] Publish the v0.3.66 Windows EXE from the versioned release commit and verify its downloadable asset size and SHA-256 digest.
2. [x] Run the full Linux and Windows test suites and packaged-startup smoke test for the published v0.3.66 source.
3. [ ] On the owner's machine, verify Firefox/Eitaa Web connection diagnostics without reading private content.
4. [ ] With the owner's token, verify EitaaYar `getMe`; separately authorize one low-risk test publication to the exact intended channel and inspect the resulting public post manually.
5. [ ] Run the Groq synthetic-only connection/quality test only if the owner has genuinely accepted every privacy, retention and free-tier gate. This is optional; ChatGPT Web remains the no-API path.
6. [ ] Verify the v0.3.67 one-click content cycle and strict single-block import on the owner's machine: public-channel snapshot → public research → topic ranking/selection → structured draft → source-membership and QA review → content-library import → exact owner approval → publication → local record and analytics.
7. [x] Keep unverified capabilities visibly marked as unverified; do not treat mocks, unit tests or successful package builds as live acceptance.
8. [x] Add a separate, versioned visual brief to channel drafts, with copy-to-clipboard handoff for manual image/video generation. [ ] Integrate actual AI image/video generation; preserve source/IP checks and the exact-attachment approval hash gate.
---

# Historical roadmap — superseded whole-business automation plan

This roadmap is governed by «سند جامع شناخت مسئله و نیاز». Milestones describe validated progress toward the business outcome, not merely completion of local app features. Do not mark a capability complete until its acceptance tests and evidence exist.

> **Historical only:** The following milestones describe an earlier whole-business automation direction. They are retained for traceability and are not active requirements, authorization, or a delivery plan. The active scope is defined in the override at the top of this document.

## M0 — Re-baseline the product and requirements
- [x] Confirm the problem/needs document as the source of truth.
- [x] Correct the product direction: the bot/system itself must execute the business workflows; the prompt library is not the runtime engine.
- [x] Retrieve the approved final `سند ورک‌فلوی متخصص.md` from the project Library (1,469 lines; 15 specialist steps, 15 AI execution steps, prompt specifications and coverage tracker) and mirror it to `docs/reference/سند-ورک‌فلوی-متخصص-و-نقشه-اجرای-هوشمند.md`. Keep the separate architect prompt clearly labelled as its source template.
- [x] Create first-pass traceable capability map in `docs/REQUIREMENTS_TRACEABILITY.md`; specialist-workflow reconciliation is now documented and traceable; execution gaps remain.
- [x] Reconcile W-01–W-15 specialist workflow, W01 A-01–A-15 business stages, and S01–S15 native registry; add per-stage IDs, acceptance criteria, decision gates and owner gates to the registry, with tests. Remaining autonomous execution and semantic-QA gaps are explicitly documented; audited revision/reopen is implemented in `docs/reference/WORKFLOW_STAGE_CROSSWALK.md`.
- [ ] Define measurable acceptance criteria for content, leads, offers, orders, project delivery, quality, owner control, costs, and reliability.
- [ ] Mark unknowns, conflicts, assumptions, and owner decisions explicitly.
**Exit:** approved requirements baseline and traceability map.

## M1 — Technical and operational feasibility (critical gate)
- [x] Research AI execution constraints; owner selected the existing ChatGPT Web session as the only AI path, with no API or paid fallback.
- [x] Respect the owner's zero-cost-only decision: no API keys, paid providers, billing setup or paid fallback are part of the product path.
- [ ] Check quotas, rate limits, privacy/data retention, terms, account eligibility, regional accessibility, uptime, and fallback options.
- [x] Establish visible ChatGPT Web access through the named Firefox profile.
- [x] Add a human-mediated web handoff: prepare mission-specific prompts locally, copy to clipboard, open ChatGPT Web, import the owner's returned answer, and save a versioned Markdown artifact with SHA-256. No browser automation or output extraction.
- [ ] Verify Eitaa Web behavior, account eligibility, channel/DM permissions, recipient consent, terms, rate limits, and actual send/receive behavior. EitaaYar is excluded.
- [ ] Evaluate local persistence, scheduling, backups, owner notifications, and costs.
- [ ] Record which requirements are feasible, conditionally feasible, or infeasible with evidence.
**Exit:** visible ChatGPT Web handoff is available; unattended zero-cost AI execution remains unresolved and must not be represented as complete.

## M2 — Local system foundation
- [x] Select local-first Windows desktop direction from owner decisions.
- [x] Implement initial Persian desktop shell and double-click launcher.
- [x] Redesign the desktop with a light theme and mission-first command center; remove manual task creation/status management from the primary owner workflow.
- [x] Add persistent mission intake for business scopes and custom project briefs, with local document copies, SHA-256 manifests and deterministic initial outlines.\n- [x] Add a zero-cost ChatGPT Web handoff for missions, hash-verified text/DOCX input, local Markdown delivery artifacts, truthful state/audit updates, and owner-feedback revisions linked to the prior delivery. The owner must send and return the response through the visible website. External actions remain disabled.
- [x] Implement local SQLite task and approval persistence.
- [x] Add audited task lifecycle controls (queued/active/blocked/done/cancelled), mandatory completion/block/cancel/reopen notes, migration of existing task databases, and Persian desktop controls.
- [x] Implement exact-message approval records and edit-as-new-request behavior.
- [x] Add dedicated persistent Firefox profile launcher for Eitaa Web and ChatGPT web.
- [x] Implement the native 15-stage business workflow registry, SQLite state, deterministic dependency gates, acceptance-evidence checks, audit events, and explicit revision/reopen flow that resets dependent stages while preserving prior evidence.
- [x] Map each S01–S15 stage to approved W-01–W-15 and A-01–A-15 IDs, specialist acceptance criteria, decision gates and owner gates; display the selected stage's detail in the desktop UI.
- [x] Add local business records for market evidence, customer segments, service offers, capability tests, leads, orders, proposals, projects/tasks, content drafts, QA reports and KPI snapshots, with validation and audit events.
- [x] Add desktop workflows for market evidence, customer segments, capability tests, owner-controlled service activation, leads, orders, order assessment, proposal drafts, customer-acceptance records, projects/tasks, task-output evidence, manual QA and KPI snapshots. No external message is sent by these operations.
- [x] Replace owner-authored task creation as the primary UX with a mission-first home screen: choose whole-business or scoped activity (personal messages, channel management, channel content), or submit a custom project brief with optional local documents. Persist mission intake, attachment hashes and an initial work outline; keep the activity list read-only.
- [ ] Implement the autonomous orchestrator, capability/tool registry, permission checks, model-driven task decomposition, safe task execution, retries/recovery and evidence-backed completion. Mission prompts are handed to ChatGPT Web; the owner manually sends and imports the response. This is not autonomous execution.
- [x] Implement persistent pending approval queue and in-app popup while the desktop app is open; exact attachment byte hashes and payload verification are implemented.
- [ ] Implement external alert delivery while the app is closed and verify its latency/reliability.
- [x] Implement consistent SQLite backup snapshots, integrity verification, and 20-copy retention.
- [x] Implement guided restore with pre-restore safety snapshot and validation of SQLite integrity/schema.
- [x] Implement configurable scheduled SQLite backups while the app is open (default 24 hours, owner toggle, 1–720 hour interval, integrity checks and 20-copy retention); manual and normal-exit backups remain available.
- [x] Implement startup integrity checks and owner-confirmed recovery from a validated snapshot; preserve the corrupt DB and WAL/SHM sidecars, and record an audit event.
**Exit:** reliable internal runtime in simulation, with no unauthorized external actions.

## M3 — Business intelligence and planning
- [x] Draft W03 customer-segment analysis and rank a narrow initial validation hypothesis using W02 evidence; owner selection remains pending.
- [x] Prepare W04 demand-validation interview plan and criteria; no outreach has been sent.
- [x] Draft W05 value proposition and W06 service-delivery design; no offer is activated or priced.
- [x] Expand W02 desk research with 63 dated evidence records (50 buyer-side project records across RGB/Karlancer/ParsCoders, five seller service pages plus one category snapshot from Anjam Midam, and seven context records).
- [x] Bundle W02 CSV with the Windows app and import all 63 stable evidence IDs into local SQLite on first startup; validate every row before an atomic transaction, reject malformed/partial files, and allow idempotent owner-triggered re-sync.
- [ ] Complete W02 with full project-identity deduplication and status/date verification, verified project outcomes/payments, normalized unit pricing and owner-approved customer interviews. A first source audit corrected E-001/E-003/E-005/E-007/E-014/E-028 and the CSV now has 63 unique IDs and URL strings; E-002/E-004 and other historical/search-page records still need direct-source verification.
- [ ] Customer segments, needs, demand validation, and opportunity ranking.
- [ ] Business model, initial offer candidates, and measurable assumptions.
- [ ] Owner-facing decision briefs only where a genuine owner decision is required.
**Exit:** evidence-based initial business plan and candidate offers, with no unsupported market claims.

## M4 — Brand and content operations
- [x] Add manual seven-criterion content QA checklist and review history in the desktop app.
- [x] Create W07 capability-test plan and synthetic Persian content sample; local AI runtime and video rendering remain blocked, so W07 is not passed.
- [ ] Finalize brand positioning, voice, visual identity, and character based on source materials and owner decisions.
- [ ] Build research-to-content workflow with source verification and IP checks.
- [x] Add structured S02 claim-to-source traceability, alternate-model review of research claims and final-post assertions, bounded page-coverage checks, page-snapshot integrity, and reviewed-source-only draft import; these are model-assisted checks, not independent verification, exhaustive extraction, source-truth validation, or IP/right clearance.
- [x] Bind each mission-imported draft's claim review to the exact title, body, source list, and media brief; any edit invalidates QA and scheduled approvals and blocks immediate or scheduled publication until a newly reviewed version is imported.
- [x] Implement the editorial calendar, content drafts, owner-managed media attachments and QA; still-image previews are embedded, while actual AI media generation and post-render OCR remain manual and MP4/PDF previews open externally.
- [x] Require structured image/video briefs with copy-ready prompts, ratio-consistent pixel dimensions, bounded video storyboards, accessible alt text and approved-copy-only overlay text; final claim review also audits factual statements and URLs in the media brief.
- [x] Implement exact destination/text/media-hash approval and hash-verified opening of attached media in the Windows default app before approval.
- [x] Add embedded previews for verified still images (JPG/JPEG, PNG, WEBP, GIF) with a 12-megapixel decode cap; animated images show their first frame only. MP4 receives bounded ISO-BMFF top-level box checks requiring ftyp/moov/mdat; PDF receives bounded numeric startxref-target checks for xref tables or xref streams. Neither format is fully decoded or malware-scanned; both use the verified Windows-default-app preview fallback.
- [ ] Complete the live Eitaa delivery/permission pilot.
**Exit:** tested content pipeline; publishing remains disabled until the Eitaa gate is passed.

## M5 — Audience, leads, offers, and orders
- [ ] Implement permitted inbound capture and customer-need extraction.
- [ ] Implement automated lead classification and follow-up drafting.
- [x] Implement a local candidate service catalog, normal/incomplete/edge capability tests, sensitive-offer independent-review gate, owner-controlled segment selection and offer activation.
- [x] Implement structured manual order registration and feasibility decisions; an order cannot qualify unless its service passed capability tests and the owner activated it.
- [x] Implement internal proposal drafts and customer-acceptance evidence records; proposal preparation does not send a message.
- [ ] Connect permitted inbound customer data and automate classification only after the Eitaa/legal/technical gate.
- [ ] Add autonomous capacity/risk assessment and verified follow-up drafting.
**Exit:** end-to-end simulated lead-to-approved-order workflow with evidence and owner control; live inbound and autonomous execution remain gated.

## M6 — Project execution and delivery
- [x] Implement local project records, task creation, task status and output-reference capture.
- [ ] Implement autonomous task decomposition and execution through a permission-checked tool registry.
- [ ] Connect only approved tools that pass security and feasibility review.
- [ ] Generate artifacts, maintain artifact versions and run deterministic tests automatically.
- [x] Implement a manual structured QA report; QA is blocked until every task is done with an output reference, and pass/fail criteria must be consistent.
- [ ] Add independent/cross-check QA and automatic defect return loops.
- [ ] Prepare a delivery package and exact customer communication for approval; external sending remains disabled.
**Exit:** tested delivery workflow for a narrow set of explicitly validated services; current project/task/QA records are manual, not autonomous.

## M7 — Controlled Eitaa Web pilot
- [ ] Complete Eitaa Web legal, technical, account, permission, and privacy review.
- [ ] Run narrowly scoped owner-approved inbound/outbound tests only where supported.
- [ ] Measure actual delivery, notification latency, failures, quotas, and operating cost.
- [ ] Keep exact-payload approval as a hard gate.
**Exit:** owner reviews evidence and explicitly authorizes any limited live operation.

## M8 — Measurement, optimization, and expansion
- [ ] Track audience quality, leads, conversion, revenue, cost, delivery quality, and owner effort.
- [ ] Improve workflows based on evidence and customer feedback.
- [ ] Add services/products only after capability tests and owner approval.
- [ ] Evaluate website expansion and eventual Farast integration without mixing current product boundaries.
**Exit:** stable, measurable business operations and a justified expansion plan.

## Reference documentation mirror (2026-11-21)
- [x] Mirror the six reference files linked from the Notion reference page into `docs/reference/`.
- [x] Add `docs/reference/README.md` with source, versioning, and document-role rules.
- [x] Verify all seven committed files by fetching them back from the private GitHub repository.
- [x] Add an explicit W-01–W-15 ↔ A-01–A-15 ↔ S01–S15 crosswalk, including dependencies, loops, acceptance criteria, owner gates and implementation gaps.

## Current status

The local desktop foundation includes the final 15-step specialist workflow and 15-step AI-execution blueprint, W/A/S stage mapping, acceptance/decision/owner gates, audited workflow revisions, exact-payload Eitaa approval queue, verified backup/restore and configurable scheduled backups while the app is open, Firefox profile registration, and a local business-operations data layer. The desktop UI now supports an audited generic task lifecycle (start, complete with result, block with reason, cancel with reason, reopen with reason) and a manual, audited lead-to-project flow: evidence, segments, capability tests, owner-controlled service activation, leads, orders, assessments, proposal drafts, customer-acceptance evidence, projects/tasks, output references, QA and KPI snapshots. This is not autonomous AI execution and sends no customer message.

W02 v0.3 contains 63 evidence records: 50 buyer-side project records across RGB, Karlancer and ParsCoders; five seller service pages and one category snapshot from Anjam Midam; seven context records. Project outcomes, payment, deduplication and field-validation work remain.

Preview v0.3.5 is published from the explicit release commit only after CI and the Windows portable build complete successfully. Latest verified Linux CI (run 44939459540): 69 passed, 2 skipped. Latest verified Windows tests (run 44939459562): 71 passed; the packaged executable passed the Windows-runner startup smoke test. The release ZIP is 14,994,999 bytes. These checks validate CI and packaging, not the owner's actual Windows GUI behavior, Firefox profile/session, live Eitaa connectivity, AI-provider access, or notifications while the app is closed. Local execution stops when the PC is off or asleep. Vitrin is not yet the completed autonomous business robot.


## v0.3.68 — interactive desktop and ChatGPT Web execution candidate

- Candidate branch: `feat/chatgpt-web-execution-and-ui-polish`, commit `cd8b12441a919da15a18f2f9f0fe1a98a287545c` at the time of this record; 24 commits ahead of main, no commits behind.
- Linux CI on that exact commit: 544 passed, 3 skipped ([run 48950062115](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/48950062115)).
- Candidate adds visible Firefox/ChatGPT page automation behind explicit one-time consent, profile/origin/composer checks, stable response capture, cancellation, background connection checks, owner-thread SQLite delivery and regression tests.
- Candidate also adjusts desktop interaction and sizing. This does not yet establish that the live authenticated ChatGPT DOM is compatible or that the owner's desktop feels polished; those require the Windows build and owner-machine acceptance.
- Remaining release gates: Windows test suite, PyInstaller one-file build, 15-second EXE startup smoke, review of the final PR diff, and owner-machine ChatGPT/GUI acceptance. Do not tag or publish v0.3.68 before all repository gates pass.
