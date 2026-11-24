# Vitrin AI v0.3.27

## Public research callback reliability

- Fix a callback-local variable shadowing issue that could interrupt the UI after Firefox research completed successfully.
- Centralize source persistence result handling and surface storage errors as a user-visible warning instead of allowing an exception to escape the Tk callback.
- Keep the public search collection, exact approval binding, mission-scoped source records, and S02 evidence rules unchanged.

## Validation

- Linux CI: 133 passed, 3 skipped.
- Windows test suite passed.
- PyInstaller one-file Windows build passed.
- Live Firefox / DuckDuckGo DOM compatibility and actual owner-machine profile isolation still require owner acceptance.
- Search snippets remain unverified leads, not full-page evidence or proof of demand.
