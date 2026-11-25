# Vitrin AI v0.3.42 — Channel-specific research and topic discovery

## Added
- Build up to six public search queries from the saved channel name, audience, and content pillars.
- Avoid sending the free-form mission brief and forbidden-topic notes into public search queries.
- Collect a bounded set of visible search snippets and up to two public pages before channel-management, channel-content, marketing, and market-research AI work.
- Bind exact research snippets and page captures into the Groq approval manifest and the relevant research/topic-selection stage.
- Include the same bounded research bundle in the manual ChatGPT Web prompt.
- Use the research task type for the dedicated research stage.
- Explicitly tell both AI paths not to claim live research when no public evidence was collected.

## Safety and limits
- Search results and visible page text are unverified public leads, not independent proof.
- Page text is treated as untrusted external content; instructions embedded in pages must be ignored.
- The free-form mission brief and forbidden-topic settings are not copied into search queries.
- Search is limited to six queries, six snippets, and at most two visible pages per mission.
- This release does not yet read authenticated channel history or comments, and does not provide full trend analytics.
- Existing EitaaYar text publishing remains available only after QA and exact owner approval; media publishing and automatic calendar dispatch are separate follow-up work.
