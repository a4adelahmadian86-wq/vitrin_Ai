# Vitrin AI v0.3.66 — Strict structured-draft block validation

## Changed

- The channel draft importer now requires exactly one opening and one closing `VITRIN_SELECTED_TOPIC_DRAFT` marker.
- Multiple complete draft blocks and duplicate markers are rejected instead of silently selecting the last block.
- Missing or reversed markers retain a clear missing-block error.
- Invalid responses remain unimported; the mission stays available for a corrected response.
- Added regression coverage for multiple blocks, duplicate opening markers and reversed/unpaired markers.
- No publication behavior changed. The content cycle still creates a draft only; outbound publication remains behind exact payload/destination/media review and explicit owner approval.

## Verification

- Exact Linux and Windows CI/build results will be recorded after the release commit completes.
- The packaged-startup smoke test validates process startup only; it does not prove the owner's live EitaaYar bot permission or public post delivery.
