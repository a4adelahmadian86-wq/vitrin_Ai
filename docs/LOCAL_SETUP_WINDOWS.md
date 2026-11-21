# Windows setup — first safe prototype

These steps are for the simulation-only safety core. They do not connect to Firefox, Eitaa, or ChatGPT.

1. Install Python 3.11 or newer from the official Python distribution. During setup, enable the option to add Python to PATH.
2. Clone the private repository to a development folder that is not synchronized to a public cloud folder.
3. Open PowerShell in the repository folder.
4. Create a virtual environment: `py -3.11 -m venv .venv`
5. Activate it: `.\\.venv\\Scripts\\Activate.ps1`
6. Install the local project and test dependency: `python -m pip install -e .[dev]`
7. Run tests: `python -m pytest`
8. Run the demo: `vitrin-ai --action send_message --destination "eitaa:test-chat" --text "نمونه پیام؛ ارسال نمی‌شود"`

Expected behavior: JSON preview clearly states `NOT_SENT`. No browser opens and no network request is made by the application.

Do not copy browser profile folders, cookies, passwords, tokens, or customer conversations into this repository. Do not enable outbound actions. The live browser adapter is not part of this prototype.
