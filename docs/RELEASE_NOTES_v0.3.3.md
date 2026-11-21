# Vitrin AI v0.3.3 — Preview

**Date:** 2026-11-21  
**Platform:** Windows 10/11 x64 portable desktop

## What's new since v0.3.2

- Startup integrity checks detect a corrupt or structurally invalid local SQLite database before the application opens it.
- If corruption is detected, Vitrin asks the owner to select a backup and explicitly confirm restoration. No snapshot is restored silently.
- The selected snapshot is validated for SQLite integrity and the required Vitrin schema before the destination is changed.
- The corrupt database is preserved under a separate timestamped filename; existing SQLite WAL/SHM sidecars are also preserved.
- Recovery uses SQLite's backup API, records a `database.crash_recovered` audit event and restores the selected snapshot. If recovery fails, the original corrupt database and sidecars are put back.
- Legacy task-only databases remain eligible for normal schema migration; they are not incorrectly classified as corrupt.
- Scheduled local backups and the audited task lifecycle from v0.3.2 remain included.

## Validation

- Linux CI (run 44937887777): 63 passed, 2 skipped (Windows-only tests).
- Windows tests and portable build (run 44937887831): 65 passed.
- Windows portable package built successfully and passed the packaged-executable startup smoke test on the GitHub Windows runner.
- These checks do not replace testing on the owner's actual Windows machine and Firefox profile.

## Recovery limits and safety

- Recovery requires an existing valid Vitrin snapshot. If none exists, the app stops and preserves the damaged database; it does not fabricate or silently reset user data.
- Restoring an older snapshot can lose changes made after that snapshot; the app asks for owner confirmation first.
- Scheduled backups run only while Vitrin is open. This is not a background service.
- This remains a manually operated local business workflow, not autonomous AI execution.
- No Eitaa inbound reader or live outbound sender; all real sending remains disabled pending adapter testing and explicit owner activation.
- No ChatGPT API, ChatGPT Web scraping, Ollama or TinyFish.
- No Groq API request is made by default; provider consent and a locally stored key are still required.
- No payment/transfer automation or external notifications while the app is closed.

## Install

1. Download `Vitrin-Windows-Portable.zip` from this release.
2. Extract the ZIP to a folder.
3. Run `Vitrin/Vitrin.exe`.

Python installation and terminal commands are not required for normal use.
