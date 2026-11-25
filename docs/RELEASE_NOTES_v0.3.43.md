# Vitrin AI v0.3.43 — Media assets and EitaaYar media publishing

## Added
- Attach image, video, or PDF assets to a content draft from the content library.
- Supported formats: JPG/JPEG, PNG, WEBP, GIF, MP4, and PDF.
- Assets are copied into the local Vitrin application-data folder, capped at 20 MB each, and stored with SHA-256 and MIME metadata.
- Content library shows attached asset names, sizes, and hashes and allows removing selected assets.
- Owner approval now binds the exact destination, full caption/text, and media file path/hash.
- After QA and exact approval, EitaaYar can send either a text-only post or one media file with a caption.
- Media caption is limited to 1,000 characters; text-only messages remain limited to 4,000 characters.
- Immediately before sending, Vitrin rechecks the current QA-passed draft, asset list, file bytes, and approval payload.
- Ambiguous outcomes are never retried automatically.

## Safety and limits
- One media file per post is supported in this release. Multiple files/albums are blocked.
- Media send uses the documented EitaaYar `sendFile` endpoint; live authenticated account delivery has not been verified in this environment.
- The owner must confirm the EitaaYar destination ID/username from the provider panel; the documented API does not expose a pre-send getChat check.
- The internal calendar is still not an automatic publisher; automatic scheduled dispatch is a separate follow-up.
- Existing channel research, topic discovery, public analytics, channel profile, revisions, QA, and text publishing remain intact.
