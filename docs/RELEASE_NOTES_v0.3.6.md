# Vitrin AI v0.3.6 — Mission-first desktop preview

## Owner experience
- Replaced the dark dashboard with a light visual theme.
- Re-centered the home screen on the owner's intent, not manual task entry.
- Added scoped mission intake for whole-business activity, personal-message review, channel management, and channel-content production.
- Added a custom-project intake flow for a short brief and optional supporting documents.
- Selected project documents are copied into the local Vitrin data area and recorded with SHA-256 hashes.
- The task page is now a read-only activity view; the owner is not expected to create or dispatch internal tasks.

## Important execution limitation
This release implements mission intake, persistence, and a deterministic initial outline. Missions are explicitly stored as `waiting_for_executor`. The autonomous agent runtime, model-driven planning, permission-checked tools, Eitaa inbound reading, and outbound transport are not implemented or enabled. No work is falsely reported as executed. Groq remains disabled pending the owner's separate consent and local setup. Outbound Eitaa messages still require exact-payload owner approval.

## Validation
- Mission intake and attachment-integrity tests added.
- CI and Windows portable build are being validated for this commit.
- Owner-machine GUI and Firefox/Eitaa session tests remain required.
