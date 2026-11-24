# Vitrin AI v0.3.26

## Public Firefox search snippets connected to S02

- Add a bounded public market-search collector using the installed Firefox browser and the isolated `Vitrin-AI` profile.
- Restrict browser navigation to the exact HTTPS DuckDuckGo HTML search endpoint.
- Read only visible result titles, URLs and snippets from the rendered DOM; do not use hidden HTTP scraping, browser storage, cookies or credentials.
- Save source records per mission, including query, engine, title, URL, snippet, collection timestamp and the explicit `search_snippet_unverified` evidence label.
- Include the exact source set in the Groq approval manifest and S02 prompt. Any source change invalidates the exact approval hash.
- Automatically collect public snippets before showing the Groq approval preview for whole-business missions. If collection fails, clear stale sources and require S02 to disclose the evidence gap.
- Preserve private inbox isolation, local attachment blocking, owner decision gates and disabled outbound actions.

## Validation

- Linux CI: 131 passed, 3 skipped.
- Windows test suite passed.
- PyInstaller one-file Windows build passed.
- The Windows PR build completed successfully; the release-publishing step was skipped as expected for a PR.
- Live Firefox / DuckDuckGo DOM compatibility and the actual owner-machine profile isolation still require the owner-machine smoke test. Snippets are not full-page verification or proof of market demand.
- No live Groq account, ZDR setting, Free-tier status or Persian quality result is claimed.
