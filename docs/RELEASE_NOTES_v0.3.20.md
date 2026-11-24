# Vitrin AI v0.3.20

## Security: exact Groq payload approval

- The Groq mission action now opens a dedicated, scrollable review window showing the **complete exact prompt** that will be sent to the provider.
- The owner explicitly confirms that exact payload only after reviewing it. The approval is bound to its SHA-256 digest.
- Immediately before the API request, Vitrin reconstructs the payload and compares its digest with the approved digest. If the mission title, brief, plan, or other prompt content changed, execution is blocked and a fresh review is required.
- Local attachments remain excluded and block this API route.
- The existing provider/privacy consent gates and locally DPAPI-protected API key remain required.
- No outbound message, publication, purchase, payment, or other external action is enabled by this change.

## Validation

- Linux CI tests and Python compilation passed.
- Windows test suite passed.
- PyInstaller one-file EXE build passed.
- Packaged Windows executable passed the 15-second startup smoke test in GitHub Actions.

## Boundaries

- Groq execution remains a single-request draft generator, not a multi-stage autonomous orchestrator or a verified browser/research agent.
- No live Groq account, key, ZDR, free-tier, network reachability, or Persian quality acceptance test is claimed.
- AI-generated results remain unverified until the owner reviews evidence and claims.
