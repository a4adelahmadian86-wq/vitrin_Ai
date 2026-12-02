# Vitrin AI v0.3.44 — Approved scheduled channel publishing

## Added
- Convert an internal content-calendar item into an owner-approved scheduled publication.
- Before scheduling, show the full post text, exact EitaaYar destination, local schedule time, and media name/size/SHA-256 in a separate review window.
- Store a snapshot of the exact text SHA-256, destination, and media manifest with the schedule.
- Background dispatcher checks due schedules every 30 seconds while Vitrin is open.
- Before dispatch, recheck QA status, exact text hash, configured destination, current media list, and media file hashes.
- Publish text through `sendMessage` or one approved media file with caption through `sendFile`.
- Mark a schedule as sending before network I/O; an interrupted process is reconciled as ambiguous and is never retried.
- Schedules more than 15 minutes late expire instead of posting stale content.
- Calendar displays ready, sending, published, ambiguous, failed, expired, and internal-only states.

## Safety and operational limits
- Automatic dispatch requires the owner to explicitly approve the full content, destination, and time in the review window.
- Vitrin must remain open and online at the scheduled time. If it is closed, the schedule may be dispatched only if the app is reopened within 15 minutes; otherwise it expires.
- A network timeout or interrupted send is ambiguous; no automatic retry is performed.
- The API response is checked for returned channel username when available. The owner should still verify public visibility in Eitaa.
- Existing calendar rows created before this version remain internal-only and will not be auto-published.
- One media file per post; media caption maximum 1,000 characters; text-only message maximum 4,000 characters.
- Live authenticated EitaaYar delivery is not performed in CI and has not been independently verified in this environment.
- Verified on 2026-12-02: Linux CI passed (197 passed, 3 skipped); Windows CI passed (200 passed); PyInstaller produced a 14.95 MB `Vitrin.exe`; the packaged executable remained running through the 15-second startup smoke test. The successful workflow uploaded the executable artifact. Live authenticated delivery to the owner's Eitaa channel remains unverified.
- Media requests now pass the documented optional Unix `date`, `title`, and `disable_notification` fields. Server-side media scheduling remains disabled until the provider behavior is verified with its test facility/live account.
- Windows packaging uses the Windows Server 2025 hosted runner; the Windows test suite and packaged startup smoke test both passed for this build.
- The settings screen now separates the AI provider settings from the dedicated EitaaYar channel-connection tab. The EitaaYar multipart upload now uses a sanitized filename and rechecks the actual byte count after reading the file.
