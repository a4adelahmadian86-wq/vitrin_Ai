# Vitrin AI v0.3.18 — Desktop startup regression fix

## Fixed

- Fixed the startup crash caused by `refresh()` updating `self.task_count` before that widget existed.
- Restored the task counter in the activity workspace and localized its display.
- Added a Windows-only integration regression test that constructs the actual Tk application, runs the initial refresh, verifies the counter and main trees, and cleans up the local store.

## Verified validation

- Windows CI: **110 tests passed** in 10.20 seconds.
- The Windows integration test constructed the actual Tk application, ran the initial refresh, and verified the task counter and primary UI trees.
- PyInstaller one-file packaging succeeded.
- The packaged executable passed its 15-second startup smoke test.
- GitHub Release asset uploaded successfully.

**Asset:** `Vitrin.exe` · 14,968,774 bytes  
**SHA-256:** `f8265d5a9dacb2dea7f1dcfab53b4f86970b227c5bc56b89929d279e2665ea3e`

This release addresses a startup defect reported in v0.3.17. It does not activate Groq mission execution or Eitaa message sending. Those remain behind their existing privacy and capability gates.
