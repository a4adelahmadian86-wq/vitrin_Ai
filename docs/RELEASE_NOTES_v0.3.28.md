# Vitrin AI v0.3.28

## Visible public source-page evidence for S02

- Extend the isolated Firefox public research workflow beyond snippets: open at most two search-result pages and capture bounded rendered body text, title, final URL and observation time.
- Validate HTTPS URLs and reject credentials, local/private IP addresses, unsafe schemes and unsafe redirects.
- Persist page captures in a separate mission-scoped table; keep search snippets and page text distinguishable.
- Include exact page text in the owner approval manifest and S02 prompt so source changes invalidate the approval hash.
- Treat all page contents as untrusted, unverified external input. Embedded instructions are not followed; captured text does not prove factual accuracy, source authenticity, currentness or demand.
- Fail closed when research persistence fails, preventing stale evidence from being sent to Groq.
- Bound collection to one result per query, 600-character snippets and at most two page captures of 2,500 characters each.

## Validation

- Linux CI: 137 passed, 3 skipped.
- Live Firefox / DuckDuckGo / third-party page compatibility and redirect behavior still require owner-machine acceptance.
- No independent source fact-checking, live Groq account test, ZDR confirmation or Persian quality benchmark is claimed.
