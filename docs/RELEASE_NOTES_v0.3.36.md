# Vitrin AI v0.3.36 — Channel Profile Preview

## Added
- Persistent channel profile editor on the main screen.
- Save channel name/topic, target audience, brand voice, content pillars, prohibited topics/claims, default CTA, and format preferences.
- New channel missions automatically include the saved profile as their persistent creative brief.
- Both manual ChatGPT Web prompts and Groq mission approval manifests receive the same channel profile context through the mission brief.
- Existing active missions are not silently rewritten when the profile changes; the new profile applies to new missions.
- Profile values are local-only and bounded by per-field and total size limits.

## Product boundaries
- Channel-only scope remains enforced.
- No project execution, private inbox, or direct user messaging.
- Eitaa channel publishing remains disabled until live authenticated channel selectors and exact approval safeguards are validated.
