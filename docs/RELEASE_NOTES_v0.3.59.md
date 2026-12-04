# Vitrin AI v0.3.59 — Accurate scheduled-publication guidance

## Changed

- Corrected the Persian content-library guidance so it no longer claims that no post can be automatically published.
- The UI now accurately explains that a scheduled publication requires completed QA and a separate explicit owner confirmation.
- Clarified that the local Windows app must remain open and online at the scheduled time; overdue schedules expire and ambiguous sends are not automatically retried.
- Retained the v0.3.58 EitaaYar media-upload correction using the documented `sendDocument` endpoint and multipart `file` field.

## Verification

- Linux CI and Windows tests, packaging, and packaged-startup smoke test are run against the exact release commit before publication.
- CI/build success does not prove the owner's live Firefox session, EitaaYar bot permissions, or public post delivery. Those still require owner-machine verification.
- No credentials were used and no live channel post was sent during development.

## Related documentation

- [Owner-machine acceptance test](OWNER_MACHINE_SMOKE_TEST.md)
- [Current roadmap and acceptance gates](ROADMAP.md)
- [Eitaa integration boundaries](EITAA_INBOX_IMPLEMENTATION.md)
