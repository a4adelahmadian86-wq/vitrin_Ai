# Vitrin AI v0.3.5 — Preview

**Date:** 2026-11-21  
**Platform:** Windows 10/11 x64 portable desktop

## What's new since v0.3.4

- Hardened W02 CSV import:
  - validates the complete header and every evidence row before writing;
  - rejects empty, malformed or duplicate evidence IDs, missing problem/date fields, and invalid source URLs;
  - performs all upserts in one database transaction and rolls back on failure;
  - stores the imported dataset version and audit event only after a successful import.
- Added regression coverage that imports the real repository W02 CSV and verifies all 63 evidence records, stable IDs, URLs and confidence values.
- Added regression coverage proving that a malformed row rejects the entire import without a partial database write.
- The existing startup import remains idempotent; the owner can trigger a manual re-sync from the business-operations tab.
- The home dashboard summarizes market evidence, segments, activated offers, leads, orders, projects/tasks, QA, content and KPI records.

## Validation

- Linux CI (run 44938809000): 69 passed, 2 skipped.
- Windows tests and portable build (run 44938808988): 71 passed.
- The packaged Windows executable passed the startup smoke test on the GitHub Windows runner.
- These checks do not replace testing on the owner's actual Windows machine and Firefox profile.

## Safety limits

- Imported market evidence is desk research, not proof of payments, customer interviews or field-validated demand.
- Re-sync updates by evidence ID; it does not delete manually added evidence.
- No Eitaa inbound reader or live outbound sender; all real sending remains disabled pending adapter testing and explicit owner activation.
- No ChatGPT API, ChatGPT Web scraping, Ollama or TinyFish.
- No Groq API request is made by default; provider consent and a locally stored key are still required.
- No payment/transfer automation or external notifications while the app is closed.
- Scheduled backups stop while Vitrin is closed or the PC is asleep/off; this is not a 24/7 hosted service.

## Install

1. Download Vitrin-Windows-Portable.zip from this release.
2. Extract the ZIP to a folder.
3. Run Vitrin/Vitrin.exe.

Python installation and terminal commands are not required for normal use.
