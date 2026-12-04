# Vitrin AI v0.3.58 — Fix EitaaYar media publication endpoint

## Changed

- Corrected the EitaaYar file-upload endpoint from the unsupported `sendFile` method to the documented `sendDocument` method.
- Kept the multipart upload field as `file` and preserved the optional caption.
- Kept public-channel destination checks and the existing explicit owner-approval gate unchanged.
- Updated the EitaaYar regression fixtures and implementation documentation to match the official method name.

## Verification

- Linux CI: 242 passed, 3 skipped on the pull-request commit.
- Windows tests: 245 passed; PyInstaller packaging and the 15-second packaged-startup smoke test succeeded on the release commit.
- Main-branch Linux CI and Windows build both completed successfully. The release workflow published the tested EXE.
- Published EXE: 15,148,431 bytes; SHA-256 `5665f800138c7d3bbdcb6c90f49b68e25290b9c34bd0dee0765ee703a53803d1`.
- EitaaYar live authentication and a real post to the owner's channel have not been performed in this development environment. The owner must still verify bot permissions and approve the first live post from the app.

## API reference

- https://eitaayar.ir/assets/download/API_eitaayar.ir.pdf
