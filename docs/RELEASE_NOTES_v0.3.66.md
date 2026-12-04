# Vitrin AI v0.3.66 — Strict structured-draft block validation

## Changed

- The channel draft importer now requires exactly one opening and one closing `VITRIN_SELECTED_TOPIC_DRAFT` marker.
- Multiple complete draft blocks and duplicate markers are rejected instead of silently selecting the last block.
- Missing or reversed markers retain a clear missing-block error.
- Invalid responses remain unimported; the mission stays available for a corrected response.
- Added regression coverage for multiple blocks, duplicate opening markers and reversed/unpaired markers.
- No publication behavior changed. The content cycle still creates a draft only; outbound publication remains behind exact payload/destination/media review and explicit owner approval.

## Verification

- Exact release commit: `ad4354093f4a78be700de1844df9d016c83c9f1d`.
- Linux CI: 271 passed, 3 skipped ([run 47337200769](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47337200769)).
- Windows tests: 273 passed, 1 skipped; PyInstaller one-file packaging and 15-second packaged-startup smoke test succeeded ([run 47337200702](https://github.com/a4adelahmadian86-wq/vitrin_Ai/actions/runs/47337200702)).
- Published EXE: 15,171,536 bytes; SHA-256 `eacaf842bccc8de4736c5d5ba392e173a59a354e679730b4041abd39d6fe0d0a`; [GitHub Release v0.3.66](https://github.com/a4adelahmadian86-wq/vitrin_Ai/releases/tag/v0.3.66).
- The packaged-startup smoke test validates process startup only; it does not prove the owner's live EitaaYar bot permission or public post delivery.
