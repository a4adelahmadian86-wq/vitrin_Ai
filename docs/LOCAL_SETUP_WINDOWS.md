# Windows setup — local prototype

The repository requires Python >=3.11. **Python 3.14.10 is compatible.** Do not downgrade or install another Python version for this project.

These steps install the local prototype only. They do not connect to ChatGPT, Firefox, or Eitaa and do not send messages.

## 1. Check prerequisites (CMD)

```bat
py --version
py -m pip --version
git --version
```

## 2. Clone the private repository into the Vitrin workspace

Create the parent folder `%USERPROFILE%\Desktop\vitrin` first. Then run:

```bat
cd /d "%USERPROFILE%\Desktop\vitrin"
git clone https://github.com/a4adelahmadian86-wq/vitrin_Ai.git
cd vitrin_Ai
```

If the repository is already cloned, do not clone it again. To receive the latest repository changes:

```bat
cd /d "%USERPROFILE%\Desktop\vitrin\vitrin_Ai"
git pull
```

GitHub may ask you to authenticate because the repository is private. Never paste a password, personal access token, or recovery code into ChatGPT or a source file.

## 3. Create and activate the isolated Python environment

Run these only once after cloning:

```bat
py -3.14 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -e ".[dev]"
```

For later sessions, activate the existing environment with:

```bat
cd /d "%USERPROFILE%\Desktop\vitrin\vitrin_Ai"
call .venv\Scripts\activate.bat
```

## 4. Run the tests

```bat
python -m pytest
```

Do not report success unless pytest actually shows all tests passing.

## Safety

Do not copy browser profile folders, cookies, passwords, tokens, or customer conversations into this repository. Outbound actions remain disabled. The live Eitaa adapter and Windows approval popup are not part of the current prototype.
