# Vitrin AI v0.3.61 — DST-safe local scheduling

## Changed

- Convert scheduled wall-clock times using the operating system's timezone rules for the target date, rather than reusing the current UTC offset.
- Reject nonexistent local times during the spring-forward transition.
- Reject ambiguous local times during the fall-back transition instead of silently choosing one of two possible publication instants.
- Keep the v0.3.60 prerequisite: a saved EitaaYar token, matching configured destination and successful no-send channel verification are required before a schedule can be created.
- Preserve explicit owner approval, QA, exact media hashes, overdue expiry and no-automatic-retry behavior.

## Verification

- New tests cover target-date winter/summer offsets, nonexistent and ambiguous DST times, and normal local-time round-tripping.
- Full Linux CI and Windows tests/package/startup smoke test must pass on the exact release commit before publication.
- CI/build success does not prove the owner's live bot admin permission or public post delivery. Those still require owner-machine verification.
- No credentials were used and no live channel post was sent during development.
