# Vitrin AI v0.3.24

## Complete 15-stage whole-business mission

The «شروع» action for the whole-business scope now follows the complete specialist workflow registry S01–S15 instead of the earlier generic six-step outline.

Each stage includes:
- Specialist purpose and expected deliverable.
- Dependency list and acceptance criteria.
- Explicit owner-decision gate.
- Stage-specific task routing (research, strategy, writing, classification, project, quality review).
- Stable S01–S15 identifier in the persisted artifact.

## Owner decisions and legacy safety

- Running the workflow does not approve customer selection, value proposition, service launch, pricing, delivery commitments, publication or external contact.
- AI outputs remain drafts and owner-decision gates remain pending.
- Pristine queued legacy six-stage business missions are upgraded to S01–S15 with an audit event.
- Legacy missions with prior progress retain their original plan and outputs; they are not silently rewritten.

## Validation and limitations

- Linux CI: 122 tests passed, 3 skipped.
- Windows test suite passed.
- PyInstaller one-file executable build passed in GitHub Actions.
- No live web browsing, Eitaa inbox/channel reading, outbound messaging or independent fact verification is added.
- The workflow is a fixed specialist stage registry, not dynamic multi-agent discovery/delegation.
- Groq account, Free tier, ZDR, network availability and Persian quality still require owner-machine validation.
