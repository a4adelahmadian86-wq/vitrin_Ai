# Vitrin AI v0.3.65 — One-click channel content cycle

## Changed

- Added a dedicated **Start full content cycle** action.
- Reads a bounded snapshot of the configured public Eitaa channel, then summarizes known/unknown view counts and topic-pillar coverage.
- Topic-pillar grouping is explicitly lexical/keyword-based; it is not represented as semantic classification or causal performance analysis.
- Creates a channel-management mission containing the observed public snapshot, then gathers bounded public research and asks the selected AI path to prioritize topics and prepare one structured post draft.
- Added a strict final-draft JSON contract and validation for the selected topic, one-line title, complete post body, CTA, hashtags and source URLs.
- The ChatGPT Web manual handoff now includes the same structured draft contract, so an owner-returned response can be imported into the content library.
- The final draft is imported only after artifact integrity, stage completeness and source-URL membership checks pass. Malformed ChatGPT Web drafts, unrecorded source URLs, and posts that exceed 4,000 characters after CTA/hashtag insertion are rejected without completing the mission, allowing a corrected response to be submitted.
- The new analysis and draft do not publish anything. Publication remains behind QA, exact destination/payload review and explicit owner approval.
- Kept channel-only scope, token-bound EitaaYar verification, send-time revalidation and no-duplicate-send behavior.

## Verification

- Linux CI on the final PR commit: 266 passed, 3 skipped. Windows tests: 268 passed, 1 skipped. PyInstaller one-file packaging and the 15-second packaged-startup smoke test passed on the exact PR commit.
- CI does not use owner credentials and does not send a live Eitaa post.
- Public-channel access requires an owner-configured public username. ChatGPT Web remains a manual handoff; the owner submits the prompt and returns the response. Groq remains optional and gated.
- Live bot permission and public post visibility still require the owner's machine and explicit approval of a harmless test post.
