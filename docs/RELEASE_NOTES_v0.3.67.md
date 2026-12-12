# Vitrin AI v0.3.67 — Channel publication safety and stability

## Changed

- Tightened public Eitaa channel identity validation. Non-canonical whitespace, malformed public post paths, non-ASCII numeric identifiers and mismatched API-returned channel usernames are rejected.
- Bound the final owner publication decision to a SHA-256 snapshot of the exact draft fields and attachment metadata. A changed title, body, sources, visual brief, QA state or media metadata invalidates the prior review.
- Kept manual drafts behind the full QA checklist while allowing AI-preflighted drafts to proceed to the single final owner decision.
- Scheduled publication now fails closed when owner approval is absent and revalidates the approved content, destination and media before network I/O.
- Hardened bounded classic-PDF cross-reference and trailer validation. Unsupported xref streams and hybrid references are rejected instead of being partially interpreted.
- Restored actual newline separators in mission feedback, market evidence and final-draft review text.
- Clarified the EitaaYar media-upload documentation discrepancy: the official PDF's method index lists `sendDocument`, while its detailed upload section describes `sendFile` and the `file` field. The client uses `sendFile`; no automatic fallback or retry is introduced.

## Verification

- Exact release commit: `5d3faa55b025f542155dcbf0fb2c92e71b32d23c`.
- Linux CI: 522 passed, 3 skipped ([run 48944297957](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/48944297957)).
- Windows tests: 524 passed, 1 skipped; PyInstaller one-file packaging and 15-second packaged-startup smoke succeeded ([run 48944297971](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/48944297971)).
- Published EXE: 21,535,693 bytes; SHA-256 `f537bf59587ba2bf46e5fcab141b38f6dddb403553f78de64e1b73a566b60a88`; [GitHub Release v0.3.67](https://github.com/a4adelahmadian86-wq/vitrin_Ai/releases/tag/v0.3.67).
- The packaged startup check validates process startup only. It does not prove live EitaaYar bot permissions, media upload acceptance or public post delivery.
- Live channel publication remains behind the owner's final approval.
