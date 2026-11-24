# Vitrin AI v0.3.18 — Desktop startup regression fix

## Fixed

- Fixed the startup crash caused by `refresh()` updating `self.task_count` before that widget existed.
- Restored the task counter in the activity workspace and localized its display.
- Added a Windows-only integration regression test that constructs the actual Tk application, runs the initial refresh, verifies the counter and main trees, and cleans up the local store.

## Validation required for this release

- Full test suite on Windows.
- Actual Tk desktop initialization in Windows CI (not just a process-alive check).
- PyInstaller one-file packaging.
- Packaged executable startup smoke test.

This release addresses a startup defect reported in v0.3.17. It does not activate Groq mission execution or Eitaa message sending. Those remain behind their existing privacy and capability gates.
