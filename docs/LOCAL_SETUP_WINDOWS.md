# Windows setup — local prototype

The repository requires Python >=3.11. **Python 3.14.10 is compatible.** Do not downgrade or install another Python version for this project. The reported pip 26.2.2 is already installed; a pip upgrade is not currently required.

These steps install only the simulation-only local core. They do not connect to ChatGPT, Firefox, or Eitaa and do not send messages.

## 1. Check prerequisites (CMD)

Open Command Prompt (CMD), then run:

```bat
py --version
py -m pip --version
git --version
```

If Git is not recognized, stop here; install Git for Windows only from its official website before continuing. Do not use random mirrors.

## 2. Clone the private repository

Run this only if the repository has not already been cloned:

```bat
cd /d "%USERPROFILE%"
git clone https://github.com/a4adelahmadian86-wq/vitrin_Ai.git
cd vitrin_Ai
```

GitHub may ask you to authenticate because the repository is private. Never paste a password, personal access token, or recovery code into ChatGPT or a source file.

If the repository folder already exists, use:

```bat
cd /d "%USERPROFILE%\vitrin_Ai"
```

## 3. Create the isolated Python environment

```bat
py -3.14 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -e ".[dev]"
```

## 4. Run the tests

```bat
python -m pytest
```

Do not report success unless pytest actually shows all tests passing.

## 5. Run the simulation

```bat
vitrin-ai --action send_message --destination "eitaa:test-chat" --text "نمونه پیام؛ ارسال نمی‌شود"
```

Expected result: JSON output with `NOT_SENT`. No browser opens and no network request is made by the application.

## Safety

Do not copy browser profile folders, cookies, passwords, tokens, or customer conversations into this repository. Outbound actions remain disabled. The live Eitaa adapter and Windows approval popup are not part of this simulation-only milestone.
