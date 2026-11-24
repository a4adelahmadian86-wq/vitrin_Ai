# Vitrin AI v0.3.31

## Public Firefox page navigation safety

- Validate HTTPS targets, host syntax, credentials, ports and reserved/local host suffixes before navigating.
- Resolve public hostnames on the owner's machine and reject any DNS answer that is not globally routable; DNS errors fail closed.
- Validate the final URL after Firefox navigation and reject unsafe redirect destinations before reading visible page content.
- Add tests for HTTP/private/reserved targets, DNS answers resolving to private addresses, and redirects to private IPs.

## Validation

- Linux CI: 147 passed, 3 skipped.
- Windows tests and PyInstaller one-file build passed on the feature branch.
- Browser navigation follows redirects before the final URL can be inspected; this residual limitation is documented.
- Live Firefox/network behavior still requires owner-machine acceptance.
