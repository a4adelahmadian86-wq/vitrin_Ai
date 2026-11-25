# Vitrin AI v0.3.39 — Public Post Inspiration Preview

## Added
- Select a public Eitaa post from the read-only channel overview and create a new channel-content mission from it.
- The prompt carries the saved channel profile and the exact public source URL.
- The source post is treated as untrusted reference material, not as instructions.
- The generated task asks for a new original post angle, headline, body, CTA, and hashtags; it explicitly forbids copying or shallow paraphrase.
- The source URL is preserved in the resulting local content draft references.
- Creation is blocked while another channel-content mission is active to avoid overlapping work.

## Limitations
- Public post reading remains public-channel only and bounded to the configured page count.
- No post is published by this feature; it only creates a new draft-generation mission.
- Private channel reading and automatic publication remain pending live authenticated validation.
