# Windows local startup

Python 3.14.10 is already installed on the target computer. This repository uses only Python standard-library modules for the initial desktop foundation.

## Start the application
Double-click start_vitrin.bat in the repository folder. It launches the Persian Vitrin desktop application without requiring the owner to open a terminal.

The first launch creates:
- %LOCALAPPDATA%\\VitrinAI\\data\\vitrin.sqlite3 — local tasks and approval records;
- %LOCALAPPDATA%\\VitrinAI\\FirefoxProfile — persistent dedicated Firefox profile used for Eitaa Web and ChatGPT web.

If Firefox is installed in a standard Windows location, the connection buttons open the requested site in this dedicated profile. Sign in directly inside Firefox. Do not share passwords or verification codes in chat.

## Current limitations
This is the first local UI foundation, not the completed autonomous robot. No Eitaa messages are sent. The app currently stores tasks and exact-message approval requests and opens the browser profile. AI execution, Eitaa reading/sending, browser task automation, customer/order/project management and backup/restore are still under development.

## Data and security
Runtime data and the browser profile are stored outside the Git repository. Never copy browser profiles, cookies, passwords, tokens or customer conversations into the repository.
