# Vitrin AI v0.3.11 — free AI providers for Iran

## Changes
- Replaced ChatGPT as the default web AI path with a selectable provider catalogue designed around no-cost access from Iran.
- Default: Globot basic chat, whose official site advertises unlimited free chatbot use.
- Alternative: 1xAi free web chat, with a limited 100,000-Toman monthly allowance and weekly cap; not treated as a free permanent API.
- Added an in-app reachability test that requests only the selected provider's landing page from the owner's current network. It submits no prompt or private data.
- Stores the selected provider in local settings and records the provider used in each mission delivery.
- Added provider privacy/quota notes and documented why direct ChatGPT/OpenAI access is not the Iran default.

## Zero-cost and safety
- No API key, API, subscription, paid provider, billing setup, or paid fallback.
- No local LLM/Ollama, preserving the existing resource policy.
- No browser automation, cookie reading, DOM scraping, or programmatic answer extraction.
- All web AI use remains manual: owner sends the prompt and imports the response.
- Web providers are third parties; do not send confidential/customer data without checking terms and authorization.

## Important verification limit
The reachability test runs from the owner's own PC. A successful probe only means the landing page responded on that network at that time; it does not detect VPN state, guarantee login, verify the free quota, or prove future availability. Run it with VPN disabled from the actual Iranian ISP.

## Sources and decision record
See [Iran free AI tools research](IRAN_FREE_AI_TOOLS.md).

## Provider selection correction
- The Firefox default is 1xAi web chat: three daily trial messages and a recurring 100,000-Toman monthly allowance with a 30,000-Toman weekly cap.
- Afarin AI is the alternative: its free model has a 3-hour and weekly usage cap. After the free quota, wait for reset; do not spend paid credits.
- Globot was excluded from the Firefox handoff because its official website currently directs users to an Android app, not a browser chat surface.
