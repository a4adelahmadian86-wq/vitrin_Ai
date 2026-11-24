# Vitrin AI v0.3.22

## Start-first command center

- Add a primary Start action on the home screen.
- Whole-business operation is selected by default; the owner can choose a narrower business domain.
- Starting a scope creates one mission without requiring the owner to write a task breakdown.
- When Groq is configured and all privacy gates are ready, the mission opens the staged-execution approval flow.
- Otherwise, Vitrin prepares the existing visible ChatGPT Web handoff; manual submission and response import remain necessary.
- Repeated Start clicks reuse an unfinished mission of the same scope instead of creating duplicate runs.
- Dedicated project intake remains separate and supports a plain-language brief and optional local files.

## Honest capability boundaries

- Personal-message and channel scopes are planning/drafting only until the Eitaa reader is validated against the owner's live account.
- No Eitaa inbox traversal, channel reading or outbound sending is claimed by this release.
- No outbound message, publication, payment or other external action is performed automatically.
- The staged Groq engine still uses the existing static mission plan; dynamic specialist discovery/delegation is future work.

## Validation

- Linux CI tests passed.
- Windows test suite passed, including Tk startup assertions for the Start control and default scope.
- PyInstaller one-file build passed.
- Packaged Windows executable startup smoke test passed in GitHub Actions.
