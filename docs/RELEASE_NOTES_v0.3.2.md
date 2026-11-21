# Vitrin AI v0.3.2 — Preview

**Date:** 2026-11-21  
**Platform:** Windows 10/11 x64 portable desktop

## What's new since v0.3.1

- Added an audited lifecycle for internal tasks:
  - queued → active;
  - active → done, blocked, queued or cancelled;
  - blocked/done/cancelled → queued only with a recorded reopening reason.
- Completing a task requires a result/output note; blocking and cancellation require a reason.
- Task status changes are written to the local audit-event log.
- Existing SQLite task databases are migrated in place without losing existing task records.
- Added Persian desktop controls for start, complete, block, reopen and cancel, with prompts for required evidence/reasons.
- Configurable scheduled SQLite backups are available while Vitrin is open (default 24 hours, adjustable from 1 to 720 hours); manual and normal-exit backups remain available, with 20-copy retention.
- Corrected W02 source attribution after direct page review: the previous E-003/E-005 attribution to AI Agent/Eitaa bot was wrong; the linked Telegram source showed two Telegram bot projects. Several RGB records now point to direct project pages, and a duplicate RGB project record was replaced with a distinct product-video brief.
- W02 CSV retains 63 records and now has 63 unique evidence IDs and 63 unique URL strings. Full identity/status/payment verification and field validation remain open.

## Validation

- Linux CI (run 44937468266): 61 passed, 2 skipped.
- Windows tests and portable build (run 44937468311): 63 passed; packaged executable startup smoke test succeeded on the GitHub Windows runner.
- Release asset: `Vitrin-Windows-Portable.zip` (14,968,750 bytes).
- These checks do not replace testing on the owner's actual Windows machine and Firefox profile.

## Not included / safety limits

- Task lifecycle is a manual local control; it is not autonomous AI task execution, a scheduler, or an unattended orchestrator.
- No Eitaa inbound reader or live outbound sender; all real sending remains disabled pending adapter testing and explicit owner activation.
- No ChatGPT API, ChatGPT Web scraping, Ollama or TinyFish.
- No Groq API request is made by default; provider consent and a locally stored key are still required.
- No automatic browser task execution, payment/transfer automation, external notifications while the app is closed, crash recovery or startup recovery. Scheduled backups stop while Vitrin is closed or the PC is asleep/off.
- Local operation stops when the computer is off or asleep; this is not a 24/7 hosted service.

## Install

1. Download `Vitrin-Windows-Portable.zip` from this release.
2. Extract the ZIP to a folder.
3. Run `Vitrin/Vitrin.exe`.

Python installation and terminal commands are not required for normal use.
