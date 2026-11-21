# Vitrin AI v0.3.1 — Preview

**Date:** 2026-11-21  
**Platform:** Windows 10/11 x64 portable desktop

## What's new since v0.3.0

- Expanded the Persian desktop business-operations UI into a manual lead-to-project workflow:
  - register and assess orders against an owner-activated, capability-tested service;
  - create internal proposal drafts and mark them ready without sending anything;
  - record customer-acceptance evidence;
  - create projects and tasks, record output references and update task completion;
  - record structured QA criteria and KPI snapshots.
- Lead status follows order qualification and recorded customer acceptance.
- QA reports enforce consistent pass/fail criteria and cannot pass while a criterion fails.
- Project QA remains blocked until all tasks are completed with output references.
- W02 market desk research expanded to 63 evidence records: 50 buyer-side project records across RGB, Karlancer and ParsCoders, five seller service pages and one category snapshot from Anjam Midam, plus seven context records. Project outcomes, payments and field validation are still not proven.
- The W/A/S crosswalk documents the final specialist workflow and the manual operations layer.

## Validation

- Linux CI: 56 passed, 2 skipped (Windows-only tests).
- Windows tests: 58 passed.
- Windows portable package built successfully and passed the packaged-executable startup smoke test on the GitHub Windows runner.
- These checks do not replace testing on the owner's actual Windows machine and Firefox profile.

## Not included / safety limits

- This is a manual, locally audited record-and-gate workflow, not autonomous AI execution.
- No Eitaa inbound reader or live outbound sender; all real sending remains disabled pending adapter testing and explicit owner activation.
- No ChatGPT API, ChatGPT Web scraping, Ollama or TinyFish.
- No Groq API request is made by default; provider consent and a locally stored key are still required.
- No automatic browser task execution, payment/transfer automation, external notifications while the app is closed, crash recovery or scheduled backups.
- Local operation stops when the computer is off or asleep; this is not a 24/7 hosted service.

## Install

1. Download `Vitrin-Windows-Portable.zip` from this release.
2. Extract the ZIP to a folder.
3. Run `Vitrin/Vitrin.exe`.

Python installation and terminal commands are not required for normal use.
