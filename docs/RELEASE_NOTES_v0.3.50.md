# Vitrin AI v0.3.50 — Consistent research provenance and verified Firefox profile reuse

## Changed

- The research stage (S02) is now identified consistently for all four active channel scopes: channel management, channel content, content marketing and market research.
- The deterministic source gate now checks the research-stage output in every channel scope against the URLs actually collected for that mission. A model-provided URL outside that evidence set blocks the stage; this does not independently prove the truth of an approved page's claims.
- The final delivery summary now correctly reports public Firefox research for every channel scope that performs S02, rather than incorrectly claiming that some researched missions had no live research.
- Eitaa, public research and approved web-provider navigation reuse an already-running Firefox session only after Marionette reports the exact dedicated Vitrin-AI profile path. Navigation opens a new tab; a session belonging to another Firefox profile is refused.
- If the dedicated profile is not running, Vitrin launches the installed Firefox with that profile and a fixed Marionette port. No browser profile database, cookies, passwords or tokens are read.
- Removed a duplicate Marionette session-cleanup method and corrected the v0.3.49 release record to reflect its successful publication.

## Regression coverage

- Parameterized tests prove that unapproved URLs are blocked at S02 in all four channel scopes and that the final artifact records research correctly.
- Firefox tests cover reuse of the matching profile, refusal of a different profile, and launch of the dedicated profile with Marionette enabled.
- Marionette tests cover profile identity capture and opening a new tab.

## Verification

- Linux CI: 224 passed, 3 skipped.
- Windows tests: 227 passed.
- PyInstaller produced the single-file Windows executable; the packaged app passed the 15-second startup smoke test.
- Release asset: 15,147,721 bytes; SHA-256 `0b4ccd206ef5a24c88322e51a03b4f8540eb4a2e94c910cbdb770487baee37ed`.
- Published by [Windows workflow run 47133474430](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47133474430); [Linux CI run 47133474742](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47133474742) also succeeded.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified. CI does not send a live post.
