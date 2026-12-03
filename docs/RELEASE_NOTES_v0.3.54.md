# Vitrin AI v0.3.54 — Seed the approved Vitrin channel profile

## Changed

- First-run channel profile now includes the verified channel identity: name `ویترین خلاق` and public username `vitrin_Ai`.
- It also seeds the owner's previously explicit choices: paying-customer-first audience, business owners/managers as the primary audience, a friendly/conversational/educational yet expert and trustworthy voice, the approved content pillars, and prohibited-topic/claim boundaries.
- The voice remains independent to Vitrin and does not use a personal name; the style reference is used only for the approved friendly educational tone.
- Default CTA and format preferences remain blank. No unsupported CTA, post length or format is invented.
- The channel profile form displays these defaults on first launch, and the same profile brief is used by mission planning and public research.

## Regression coverage

- Updated tests verify all seeded fields against the explicit owner choices and confirm CTA/format preferences stay blank.
- Existing profile persistence and validation tests remain in place.

## Verification

- Linux CI: 230 passed, 3 skipped.
- Windows tests: 233 passed.
- PyInstaller produced the single-file Windows executable; the packaged app passed the 15-second startup smoke test.
- Release asset: 15,148,461 bytes; SHA-256 `35672bc84798fd9f8a24bc032916348e0f214a908295b0b2e8286ec63ecdcef1`.
- Published by [Windows workflow run 47139431256](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47139431256); [Linux CI run 47139431490](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47139431490) also succeeded.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified. CI does not send a live post.
