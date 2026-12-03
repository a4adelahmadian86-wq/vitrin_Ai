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

- This preview release is published only after the Linux CI and Windows workflow succeed.
- The Windows workflow runs the full test suite, creates the single-file `Vitrin.exe`, and performs a 15-second packaged-startup smoke test before the release step.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified. CI does not send a live post.
