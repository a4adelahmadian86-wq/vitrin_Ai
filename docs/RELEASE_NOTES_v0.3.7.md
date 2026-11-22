# Vitrin AI v0.3.7 — Internal mission execution preview

## What's new
- Start-first business command center with whole-business and independently selectable operating scopes.
- Added business domains for marketing, sales, customer operations, projects and market research.
- Added a bounded internal mission executor behind the explicitly authorized Groq adapter.
- New missions dispatch in a background worker only after all four owner consent settings are enabled, the API key is stored locally with Windows DPAPI, and a connection test succeeds.
- Text/structured-text and DOCX attachments are SHA-256 verified before model processing. Unsupported formats stop safely rather than being ignored.
- Internal deliverables are saved as local Markdown files with model, timestamp and SHA-256 evidence.
- Mission states and activity rows reflect running, completed and failed outcomes.
- Owner feedback can create a linked revision that includes the previous delivery and original documents.

## Safety and limitations
- This is an early internal execution slice, not a general autonomous business operator or multi-agent workforce.
- No live Groq account or API request was used during this build. The owner must independently verify the account is still Free, enable Zero Data Retention, accept U.S. processing, store the key locally and run the connection test.
- Groq quotas, regional availability, account billing status and Persian output quality are not remotely verified by Vitrin. Never add a payment method or upgrade if zero spend is required.
- The executor has no Eitaa, browser automation, outbound messaging, publication, purchasing, payment or irreversible-action capability.
- No outbound communication is performed. Future communication must retain exact destination/text/attachment approval.
- PDF and other unsupported document formats currently fail closed.
- Local operation requires the owner's Windows PC and Vitrin to remain running. This is not a 24/7 cloud service.

## Verification
- CI: 85 tests expected (confirm the linked GitHub Actions run before relying on this package).
- Windows package: PyInstaller on Windows 2022 with executable startup smoke test.
- Owner-machine smoke test remains necessary for Firefox profile, account sessions, DPAPI and real UI behavior.

## Upgrade
Extract the portable ZIP and run `Vitrin.exe`. Existing local data remains under `%LOCALAPPDATA%\\VitrinAI`; back up the local database before upgrading.
