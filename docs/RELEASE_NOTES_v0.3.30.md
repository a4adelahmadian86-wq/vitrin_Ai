# Vitrin AI v0.3.30

## Mission artifact integrity verification

- Verify stored SHA-256 for every completed stage artifact before downstream context reuse and final delivery assembly.
- Stop on missing, unreadable, malformed or modified artifacts rather than silently skipping completed work.
- Move prior-artifact loading inside the stage failure handler so integrity errors are audited and do not leave a stage stuck in `running`.
- Preserve resumability when artifacts remain intact.

## Validation

- Linux CI: 144 passed, 3 skipped.
- Integration test simulates a failed stage, tampers with a completed prior artifact, and confirms resume is blocked before another provider request.
- Windows tests and packaging are to be checked in the release workflow.
- Integrity checks verify file consistency only, not factual correctness or independent QA.
