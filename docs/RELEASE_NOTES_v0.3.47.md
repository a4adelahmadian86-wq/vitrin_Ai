# Vitrin AI v0.3.47 — One-click channel content cycle

## Added
- Add a primary Home action: "Start automatic content cycle".
- With a public channel username configured, fetch the visible public channel snapshot and automatically launch performance analysis, public research, topic selection, and selected-topic draft generation.
- If no public username is configured, start the same topic/research/draft flow from the saved channel profile without public performance metrics.
- If public page retrieval fails, fall back to channel profile plus public research rather than stopping the workflow.
- Automatically opens the exact newly generated draft in the content library after successful structured import.
- Prevent duplicate public-channel fetch requests while one fetch is running.

## Safety and limitations
- Public analytics still use only visible public posts and configured page limits.
- A private channel can be a publishing destination through EitaaYar, but private history is not read by this workflow.
- With Groq configured, generation can run through the API. Without it, the ChatGPT Web path remains a manual handoff: the owner submits the prompt and imports the response.
- The cycle creates a draft only; QA, owner review, destination confirmation, and publishing approval remain required.

- Home now presents EitaaYar API token/channel setup and a safe getMe connection test as the primary publishing connection. Firefox is explicitly optional and is not required for sending or scheduling channel posts.
