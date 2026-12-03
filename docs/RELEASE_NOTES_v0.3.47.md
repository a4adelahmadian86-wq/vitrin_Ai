# Vitrin AI v0.3.47 — Public-channel-only EitaaYar publishing

## Changed

- Numeric EitaaYar chat IDs are rejected. The configured destination must be a public channel username.
- The no-send connection test now verifies both the bot token (`getMe`) and that the configured username resolves to a public Eitaa channel page containing posts.
- Saving connection settings clears the previous channel-verification marker. Immediate and scheduled publication remain blocked until the current channel passes verification.
- EitaaYar send responses must identify the same username and report `chat.type=public`. Missing or mismatched identity is treated as an ambiguous outcome; the app never retries it automatically.
- The client applies the same public-channel identity checks to text and file publication, preventing the active publication flow from being used as a private-message sender.
- Defense-in-depth guards now reject legacy non-channel scopes inside the Groq executor and both ChatGPT Web handoff preparation and response import.
- Immediate publication remains asynchronous, with the durable one-shot send marker committed before network I/O.

## Verification

- Linux CI: 212 passed, 3 skipped.
- Windows test suite: 215 passed.
- PyInstaller produced the single-file Windows executable.
- The packaged executable passed the 15-second startup smoke test.
- The successful Windows workflow uploaded the executable artifact.
- Live authenticated EitaaYar delivery to the owner's real channel remains unverified. This is a preview release; no live message was sent during CI.
