# Vitrin AI v0.3.37 — Public Channel Read-only Preview

## Added
- Optional public Eitaa channel username in the saved channel profile.
- A read-only reader for the official public page `https://eitaa.com/{username}`.
- Extract currently visible public posts, IDs, text, timestamps, view counts, and same-origin photo URLs.
- Public channel overview window with visible post list and view summary.
- Strict username validation, HTTPS-only requests, same-origin-only redirects, response size limit, request timeout, and same-origin media URL filtering.
- No login, cookies, credentials, private inbox, or external write operations are used by this reader.

## Limitations
- Public channels only; private channels are not supported by this reader.
- Only the posts present in the current public HTML response are read; no full-history pagination.
- HTML selectors are unofficial and may change.
- Missing view counts are shown as unknown.
- Automatic channel publication remains disabled pending live authenticated channel validation and exact approval safeguards.
