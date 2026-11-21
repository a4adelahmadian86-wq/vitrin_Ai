# Resource and installation policy

## Target environment
- Windows 10, 64-bit.
- Python is not installed yet.
- Keep the local coordinator lightweight and idle when not in use.

## Runtime design
- Python 3.13, 64-bit, per-user installation is the planned baseline.
- Use the Python standard library for the core wherever possible.
- Install only small, pinned dependencies needed for the browser adapter and tests.
- No local LLM, Ollama, Docker, WSL, database server, background worker pool, or always-on service in the first release.
- Use SQLite only if persistent structured local state becomes necessary; it is included with Python.
- Run on demand or on a user-triggered schedule, not as a permanent background process.
- Keep browser automation separate from the core process and start it only for a task.
- Browser profile, session, cache, and local runtime data stay outside the Git working tree.

## Python installation
Use the official 64-bit Windows installer from python.org. Prefer a per-user install; enable the Python launcher and PATH option. Do not download installers from unofficial mirrors or run opaque PowerShell one-liners. If python.org is unreachable from the user's network, first try the official Microsoft Store listing published by Python Software Foundation, or download the official installer through a trusted network and transfer it. Never bypass TLS/certificate checks or disable antivirus to install.

Official reference: https://docs.python.org/3.13/using/windows.html

## Network constraints
- No proxy, VPN, DNS override, or filtering bypass is configured automatically.
- Test access to each required official source separately.
- If GitHub works but Python package hosts do not, use official offline installers/wheels after verifying hashes and provenance.
- Do not add third-party package mirrors until their operator, integrity model, and availability are reviewed.
- No package manager should silently install or update dependencies.

## Windows security note
Windows 10 Home/Pro reached end of support on October 14, 2025. Before storing authenticated Eitaa or ChatGPT sessions on this machine, the owner should check eligibility for Windows 11 or enroll in Microsoft's Consumer ESU if available. Until the OS security situation is addressed, keep account automation read-only and avoid storing sensitive customer data. Official guidance: https://support.microsoft.com/en-us/windows/deployment/updates-lifecycle/windows-10-support-has-ended-on-october-14-2025

## Resource target
The coordinator should use negligible CPU/RAM while idle, launch components only on demand, and avoid local model downloads. Browser and ChatGPT usage will consume their normal resources independently.
