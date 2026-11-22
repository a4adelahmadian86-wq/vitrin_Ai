# Vitrin AI v0.3.8 — execution-state integrity fix

This maintenance release corrects the mission activity ledger so planned work packages are never reported as independently completed merely because a single internal deliverable was generated.

## Changes
- Planned work packages now remain visibly marked as planned/not executed.
- A separate execution step records the actual internal Markdown deliverable.
- Failure states apply to the actual delivery attempt without rewriting the planned work packages as failed.
- The linked owner-feedback revision flow remains available.

## Boundaries
All v0.3.7 limitations remain: Groq requires explicit owner consent, locally stored API key and a successful connection test; no live provider request is performed during the build; no Eitaa/browser automation, outbound messages, publication, payments or irreversible actions; unsupported document formats fail closed; local operation requires the owner's PC and Vitrin to remain running.

## Verification
- Linux CI: 83 passed, 2 skipped.\n- Windows test suite: 85 passed.\n- Windows portable ZIP built successfully and packaged executable passed startup smoke test.\n- Published as GitHub prerelease v0.3.8.\n- The owner-machine smoke test is still required.
