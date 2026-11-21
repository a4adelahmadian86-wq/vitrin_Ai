# Proposed architecture

## Design principle
Local-first, human-supervised, fail-closed. The local process coordinates browser interaction, but the owner remains the authority for every external action.

## Components
1. **Desktop launcher** — starts/stops the local app and displays health status.
2. **Firefox profile manager** — opens one named, dedicated profile; never attaches to the owner's everyday profile.
3. **Browser adapter** — exposes a small set of typed operations; no arbitrary JavaScript execution or unrestricted browsing in the first release.
4. **Task orchestrator** — runs a declared workflow with explicit states.
5. **Approval service** — creates an approval request containing action, destination, exact payload, preview, and one-time identifier.
6. **Policy engine** — rejects any outbound operation without a valid matching approval.
7. **Audit writer** — records timestamp, workflow ID, action category, result, and payload hash; content is omitted/redacted by default.
8. **AI adapter** — initially ChatGPT web UI operated by the owner. A supported API can be assessed later; do not store API keys in source control.

## Initial allowed operations
- Open the dedicated Firefox profile.
- Navigate only to configured Eitaa and ChatGPT origins.
- Read a page explicitly selected by the owner.
- Extract only the minimum selected content needed for the current task.
- Draft a response locally for owner review.

## Initially prohibited operations
- Click Send, Publish, Submit, Pay, Accept, Delete, or similar consequential controls.
- Send bulk messages or access unrelated chats/contacts.
- Read all account history or scrape pages in bulk.
- Download attachments automatically.
- Change account settings, security settings, or profile data.
- Use any other browser profile or local files outside the project runtime directory.

## Approval protocol
An approval request must show:
- action type;
- account/context label and exact destination;
- complete message/content to be sent;
- attachments, if any;
- irreversible or commercial consequences;
- unique request ID and expiration.

Approval is one-time and applies only to the exact displayed content and destination. The app must compare a canonical payload hash immediately before execution. If anything changes, require new approval. The initial release will only simulate the action and report what would have happened.

## Failure behavior
- Unknown page, unexpected dialog, selector ambiguity, redirect, timeout, or changed page structure => stop.
- Browser disconnect or process restart => discard pending approvals.
- Any uncertainty about destination or account => stop and ask owner.
- Never retry an outbound action automatically.

## AI and ChatGPT integration
The first version does not programmatically extract ChatGPT cookies or private browser storage. It may use the ChatGPT website in the dedicated profile with the owner's explicit sign-in, but automation against a consumer web interface can be brittle and may be restricted by service changes. Prefer manual owner interaction until a supported integration is evaluated.

## Local network boundary
The app should listen only on loopback if a local UI server is needed. No public tunnel, port forwarding, cloud relay, or remote-control service.
