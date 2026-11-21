# Vitrin AI v0.3.0 — Preview

**Date:** 2026-11-21  
**Platform:** Windows 10/11 x64 portable desktop

## What's included

- Persian RTL desktop application and local SQLite persistence.
- Firefox profile discovery and registration through the native `profiles.ini`; the selected owner profile is reused, without reading browser cookies or credentials.
- Native 15-stage business workflow mapped to the approved specialist workflow (W-01–W-15), business stages (A-01–A-15) and software stages (S01–S15).
- Per-stage specialist acceptance criteria, decision gates and owner gates surfaced in the UI.
- Audited workflow revision/reopen: reopening a stage resets dependent active/completed stages while retaining prior evidence in the event history.
- Exact-payload Eitaa message approval queue with destination, text and attachment SHA-256 binding; editing creates a new request.
- Local business operations records for market evidence, customer segments, service offers, capability tests, leads, orders, proposals, projects/tasks, content drafts, QA reports and KPI snapshots.
- Service readiness requires normal, incomplete and edge capability tests. Sensitive offers additionally require independent review. The owner must select the customer segment and activate a tested offer before orders can qualify.
- Project QA is blocked until all project tasks are done and each has an output reference.
- SQLite backup and guided restore with integrity/schema checks.
- Initial business-operations workspace for recording market evidence, segments, candidate offers, capability tests, leads and content drafts.
- Groq setup remains disabled until all owner consents are explicitly given; no API key or external AI request is included in this release.

## Validation

- Linux CI: 56 passed, 2 skipped (Windows-only tests).
- Windows tests: 58 passed.
- Windows portable package built successfully and passed the packaged-executable startup smoke test on the GitHub Windows runner.
- The CI/package checks do not replace testing on the owner's actual Windows machine and Firefox profile.

## Not included / safety limits

- No Eitaa inbound reader or live outbound sender; all real sending remains disabled pending adapter testing and explicit owner activation.
- No ChatGPT API, ChatGPT Web scraping, Ollama or TinyFish.
- No Groq API request is made by default; provider consent and a locally stored key are still required.
- No autonomous AI task orchestrator, unattended browser task automation, automatic customer/order/project execution, payment/transfer automation, external notifications while the app is closed, crash recovery or scheduled backups.
- Local operation stops when the computer is off or asleep; this is not a 24/7 hosted service.
- Market research W02 is still desk research. Its 44 evidence records do not prove payments, customer demand at scale or service profitability.

## Install

1. Download `Vitrin-Windows-Portable.zip` from this release.
2. Extract the ZIP to a folder.
3. Run `Vitrin/Vitrin.exe`.

Python installation and terminal commands are not required for normal use.
