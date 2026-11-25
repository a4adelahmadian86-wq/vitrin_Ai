# Vitrin AI v0.3.32

## Eitaa Web origin validation

- Replace prefix-based URL checks with strict HTTPS origin validation for the exact `web.eitaa.com` hostname.
- Reject lookalike domains, user-info URL tricks, non-HTTPS schemes and unexpected ports before navigation or DOM inspection.
- Add regression tests proving rejected destinations are not navigated to and message extraction is blocked on lookalike origins.

## Validation

- Linux CI: 149 passed, 3 skipped.
- Windows test suite passed.
- PyInstaller one-file Windows executable built successfully and passed the automated 15-second startup smoke test on the PR build.
- Live authenticated Eitaa DOM behavior remains unverified; this release does not claim complete inbox reading, channel enumeration or outbound messaging.
