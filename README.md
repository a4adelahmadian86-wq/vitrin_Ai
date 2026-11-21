# Vitrin AI — Local-first support application

Vitrin's business objective is defined by **شناخت مسئله.md / سند جامع مسئله و نیاز**. That document is the product and business source of truth. The local application is only supporting infrastructure; it is not the business itself and must not redefine the objective.

## Critical separation: business goal, ChatGPT prompts, local bot

There are three distinct things:

1. **Problem/needs document** — defines what Vitrin must ultimately become and what success means. All work must remain aligned with it.
2. **Execution prompt library** — prompts A-01 to A-15 and AUX-01 to AUX-05 are instructions for ChatGPT. The owner supplies these prompts to ChatGPT one by one. ChatGPT executes each prompt in sequence, creates the requested outputs, and advances toward the objective. These prompts are NOT a prompt engine, workflow registry, or executable prompt library embedded in this local bot.
3. **Vitrin local bot/application** — a practical support tool for local files, task/artifact organization, deterministic checks, persistent message-approval queue, and eventually carefully validated Eitaa operations. It does not replace ChatGPT as the executor of the prompt library.

The specialist workflow document is a reference for understanding the intended process and its quality gates. It does not mean the prompt library should be embedded in the bot.

## Operating principle

ChatGPT performs the substantive reasoning and executes the owner-supplied prompts sequentially. The local application supports the surrounding operational tasks. Do not invent a parallel generic workflow or make the bot the owner of prompt execution.

## Owner approval

The owner must explicitly approve each outbound message immediately before it is sent to an Eitaa channel or individual recipient. The preview must show exact destination, complete text, and exact attachments, with Approve / Reject / Edit.

- Silence, closing the popup, delay, or restart never means approval.
- Pending requests remain stored until the owner responds; no arbitrary expiry.
- Approval is single-use and bound to exact destination, content, and attachment hashes.
- Any change creates a new approval request.
- Internal work and local file operations do not require owner approval.
- No separate approval prompts for internal decisions, research, drafts, or file creation.

## Current technical status

On 2026-11-21, the owner ran the initial policy tests successfully: **6 passed**. This validates only the current safety-policy tests. The app is not yet connected to ChatGPT, Firefox, or Eitaa and cannot send messages.

## Technology constraints

- Python local coordinator, SQLite, and a lightweight Windows interface.
- ChatGPT website is used directly by the owner; no paid API and no local LLM/Ollama.
- Do not automate ChatGPT website sessions, scrape responses, or access cookies/session data.
- Eitaa integration is not assumed available until official access and permissions are verified.
- Notion is for project records; GitHub is for code and technical documentation.
- Keep credentials, browser profiles, cookies, tokens, and customer data outside Git.

## Windows setup

Python 3.14.10 is compatible. Follow [Windows setup](docs/LOCAL_SETUP_WINDOWS.md).
