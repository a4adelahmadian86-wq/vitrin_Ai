# Vitrin AI v0.3.14 — owner-first interface preview

## What changed
- Replaced the multi-tab technical dashboard with a single Persian owner-facing home screen.
- The main screen now focuses on the three intended activities: project execution, channel messages, and private messages.
- Project intake, recent project deliveries, and the approval inbox are available together on the main screen.
- Removed technical workspaces from normal navigation; internal modules remain in the application for later development.
- Corrected light-theme panel label backgrounds for more consistent contrast.

## Important capability limits
- Project work still uses the existing manual web-AI handoff: Vitrin prepares the prompt, opens the selected provider in Firefox, and the owner submits it and imports the response.
- Eitaa private-message reading, channel reading, and outbound sending are not implemented or owner-account tested. The two messaging activities are visibly marked unavailable; no messages are read or sent.
- Approving a stored message request does not send it in this release.
- This is a preview build, not an autonomous business operator yet.

## Download
The Windows portable single-file executable is published as `Vitrin.exe` in the GitHub release assets.
