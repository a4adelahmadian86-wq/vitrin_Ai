# Vitrin AI v0.3.4 — Preview

**Date:** 2026-11-21  
**Platform:** Windows 10/11 x64 portable desktop

## What's new since v0.3.3

- Added an evidence-based seven-point manual content QA checklist:
  1. sources and claims verified;
  2. facts and numbers checked;
  3. media and font rights cleared;
  4. privacy and consent checked;
  5. brand voice checked;
  6. proofreading and formatting completed;
  7. platform policy checked.
- A content draft can be marked passed only through a complete checklist with every criterion true. Any failed criterion blocks the draft.
- Every QA review is stored as a separate record with the complete checklist and reviewer notes; later reviews do not overwrite earlier history.
- Directly setting a content draft to passed or blocked without a complete checklist is rejected.
- Added Persian desktop UI for the content QA checklist and review history. This does not publish or send content.

## Validation

- Linux CI (run 44938581084): 66 passed, 2 skipped.
- Windows tests and portable build (run 44938581085): 68 passed.
- The packaged Windows executable passed the startup smoke test on the GitHub Windows runner.
- Release asset Vitrin-Windows-Portable.zip: 14,993,706 bytes.
- These checks do not replace testing on the owner's actual Windows machine and Firefox profile.

## Not included / safety limits

- Content QA is a manual owner-operated checklist, not independent automated fact-checking or legal review.
- Automated market research, editorial calendar, media asset management, autonomous content generation and publication remain open.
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
