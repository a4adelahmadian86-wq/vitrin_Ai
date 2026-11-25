# Vitrin AI v0.3.40 — Public Channel Analytics Preview

## Added
- Calculate descriptive statistics for the posts visible in the current public-channel snapshot.
- Show average and median views using only posts whose view count is actually available.
- Show the number of posts with unknown view counts and posts containing visible photos.
- List the three highest-view posts in the current sample.
- Keep analytics local and read-only; no account login or channel mutation is involved.

## Accuracy notes
- Unknown view counts are excluded from averages and rankings, never silently converted to zero.
- These are snapshot-level descriptive metrics, not reach, engagement rate, follower growth, or full-channel analytics.
- Results are limited by the public-page parser and the configured page cap.
- Automatic publication and private-channel analytics remain disabled pending live authenticated validation.
