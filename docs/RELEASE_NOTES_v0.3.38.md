# Vitrin AI v0.3.38 — Public Channel History Preview

## Added
- Bounded pagination of public Eitaa channel HTML using the official page's `before` cursor.
- Five pages are read by default; the reader enforces a hard maximum of ten pages per call.
- Small delay between page requests, deduplication by post ID, and stop conditions for empty/repeated pages.
- Overview reports how many pages were read and warns when the page cap may leave older posts unseen.
- Existing HTTPS, exact-origin redirect, response-size, timeout, and media-origin guards remain in place.

## Limitations
- Public channels only; private channels are not supported by this reader.
- This is a bounded recent-history read, not an unlimited archive.
- Public HTML selectors are unofficial and may change.
- No login, private inbox, posting, editing, deleting, or media upload.
