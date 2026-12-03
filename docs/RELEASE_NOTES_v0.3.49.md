# Vitrin AI v0.3.49 — Safer scheduled-publication startup and private-header diagnostics

## Changed

- If the background worker for a due scheduled publication cannot be started, the durable `sending` state is immediately converted to `ambiguous`, the in-process lock is released, and the item is explicitly marked for manual inspection. It is never put back into the automatic retry queue because the worker may have started before raising.
- Eitaa Web connection diagnostics now expose a conversation title or peer identifier only when the visible page has a verified channel marker. Private conversation headers and peer IDs are not surfaced in diagnostics.
- The active workflow remains channel-only. Private inbox ingestion, personal messaging, and customer/project execution are not exposed as active features.
- The README release-note link and the current-state roadmap were reconciled with the verified v0.3.48 release. A duplicate startup assertion was removed.

## Regression coverage

- Added a failure-injection test for scheduled-publication worker startup failure and the no-retry/ambiguous state.
- Added a test proving private conversation titles and peer IDs are blank in Eitaa channel diagnostics.
- Existing one-shot publication, exact payload/hash checks, public-channel identity checks, and owner approval tests remain in place.

## Verification

- Linux CI: 216 passed, 3 skipped.
- Windows tests: 219 passed.
- PyInstaller produced the single-file Windows executable; the packaged app passed the 15-second startup smoke test.
- Release asset: 15,144,808 bytes; SHA-256 `2bb0e0808a735036a2117e0b248ecc5d93d0638b2fc2cf7f3989c85a2859f3bc`.
- The Windows workflow builds a single-file `Vitrin.exe` and runs a 15-second packaged-startup smoke test before the release step.
- Live authenticated EitaaYar delivery to the owner's actual channel remains unverified; this remains a preview release. No live post is sent by CI.


## GitHub Release publication status

The CI and Windows build/test stages succeeded, but the final GitHub Release creation step returned HTTP 403 (Resource not accessible by integration). The workflow already requests `contents: write`; the repository-level Actions `GITHUB_TOKEN` default is currently restrictive. The validated Windows executable remains available in the Actions artifact for run [47131259004](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47131259004). After changing Settings → Actions → General → Workflow permissions to **Read and write permissions**, rerun the Windows build job to publish the release.
