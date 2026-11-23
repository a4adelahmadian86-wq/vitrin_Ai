# Vitrin AI v0.3.12 — ChatGPT Web free path restored

## Changes
- Restored ChatGPT Web as the sole recommended AI provider and default.
- Removed 1xAi and Afarin AI from the provider selector because comparative quality, speed and reliability were not established.
- Preserved the installed Firefox integration and persistent Vitrin-AI profile.
- Updated the local reachability probe to check only the ChatGPT landing page; it does not verify sign-in or submit prompts.
- Updated owner-facing guidance, architecture and resource policy to prioritize answer quality while keeping the AI path zero-cost.

## Free-use and safety
- Uses the owner's ChatGPT Free account in the visible website; no API key, paid API, subscription, payment or paid fallback.
- ChatGPT Free supports everyday text chat, while model/tool limits and response speed can vary. If a free limit is reached, wait for reset; never upgrade or pay.
- No browser automation, cookie reading, DOM scraping or programmatic response extraction.
- The owner manually submits prompts and imports responses.
- Do not submit confidential/customer-sensitive information without authorization and privacy review.

## Verification
- Automated tests cover provider selection, reachability probe behavior and manual response handoff.
- A successful landing-page probe is not proof of account sign-in or a successful chat. The owner must complete one harmless manual exchange in the Vitrin-AI Firefox profile.
- Actual no-VPN access is based on the owner's report and must be verified on the owner's own connection.

## Official reference
- https://help.openai.com/en/articles/9275245-chatgpt-free-tier-faq
- https://chatgpt.com/pricing/
