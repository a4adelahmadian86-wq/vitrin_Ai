# Vitrin AI v0.3.33 — Channel Content Assistant Preview

## Product scope change
- Refocus the owner-facing application on channel content and channel growth.
- Replace project and private-message home cards with content creation, editorial planning, and audience/content research.
- Restrict new missions in the core domain layer to channel management, channel content, marketing, and market research.
- Preserve historical local records while filtering non-channel missions from the content activity view.
- Allow channel-content briefs and source assets so that content revisions can carry context and previous deliverables.

## Connection truthfulness
- Remove the experimental private-message reader from the visible connection screen.
- Eitaa connection UI now clearly states that it only opens Eitaa Web; automated channel reading, analytics synchronization, and publication are not yet implemented or live-tested.
- ChatGPT Web remains a manual prompt/response handoff, not an authenticated application connection.
- Groq remains optional and requires the existing explicit consent gates and a successful live API benchmark.

## Important limitations
- This preview does not publish posts to Eitaa automatically.
- This preview does not read private messages or send direct messages.
- This preview does not execute software or customer projects.
- No authenticated Eitaa owner-account test was possible in CI; do not treat browser launch as a verified connection.

