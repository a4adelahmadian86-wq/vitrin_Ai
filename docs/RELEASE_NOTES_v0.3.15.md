# Vitrin AI v0.3.15 — Firefox launch reliability

## Changes
- Vitrin now creates its dedicated `Vitrin-AI` Firefox profile automatically when the profile is missing.
- The user's default/personal Firefox profile is left untouched.
- Firefox launch errors are surfaced in Persian instead of showing a misleading “prompt ready” message.
- Mission dispatch stops when ChatGPT could not be opened successfully.
- Added tests for dedicated-profile bootstrap and rejection of unsafe URL schemes.

## Validation limits
- Automated tests validate profile registration and launch-flow behavior with mocked Firefox processes.
- A real launch on the owner's Windows machine is still required to verify Firefox installation paths and behavior when another Firefox profile is already running.
- This release does not automate reading ChatGPT responses. OpenAI's current Terms of Use prohibit automatically or programmatically extracting data or Output from ChatGPT. Therefore Vitrin must not scrape the response or read browser session data.
- The next permissible improvement is to automate safe navigation and prompt handoff while keeping response review/import explicit, unless OpenAI provides a supported integration route for automated output retrieval.

## Download
The tested Windows portable executable will be published as `Vitrin.exe` in this GitHub release.
