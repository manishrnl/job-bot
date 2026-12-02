# 🤖 JOB-BOT

**A profile-driven job search assistant for tailored resumes, application preparation, and tracking.**

jobbot imports a candidate profile, discovers matching jobs, tailors application materials to each
job description, and maintains local application history. LinkedIn workflows include browser-based
application support. Google Jobs is a discovery and document-preparation workflow; the user submits
applications on employer sites.

> ⚠️ Review [risks and troubleshooting](./docs/safety-and-troubleshooting.md) before using any live
> application workflow.

## 🧭 Setup sequence

Follow these steps in order: install project dependencies first, configure credentials second, then
import your profile and run commands.

### 1. 🧰 Prerequisites

- 🐍 Python 3.10 or later.
- 🌐 Jobbot automation uses installed Chrome when available, with Playwright Chromium as a fallback.
  Excel LinkedIn links open in Microsoft Edge. Install Edge from
  [microsoft.com/edge/download](https://www.microsoft.com/edge/download) before using the tracker.
- 🖥️ Node.js 20.19+ or 22.12+ is required for the React dashboard.
- 🟩 Node.js 18+ only if you plan to use Claude Code, Gemini CLI, or Codex CLI.

### 2. 📦 Install dependencies

Clone the repository, enter the project directory, and run the platform setup script. It creates
`.venv`, installs packages from `requirements.txt`, installs Chromium for Playwright, and creates
private, split configuration files under `settings/`.

**Windows (PowerShell):**

```powershell
git clone https://github.com/manishrnl/job-bot.git
cd jobbot
powershell -ExecutionPolicy Bypass -File setup.ps1
```

**macOS / Linux:**

```bash
git clone https://github.com/manishrnl/job-bot.git
cd jobbot
./setup.sh
```

### 3. 🔐 Configure provider credentials

Edit the appropriate file under `settings/` after setup. Credentials are provider-specific; choose an AI backend and
configure its authentication before `jb init`, because profile extraction uses AI.
Setup creates `.env` from the blank `.env.example` template. Put API keys in the ignored root
`.env` file; the app reads them into its runtime configuration without saving them back to YAML.

| Provider | Authentication and configuration |
|---|---|
| ☁️ OpenAI-compatible API | Set `ai.backend: api`, `ai.api_base`, and `ai.api_model` in `settings/ai.yaml`; put the key in `.env` as `AI_API_KEY` (or `OPENAI_API_KEY`). `AI_API_BASE` can also be set in `.env`. |
| 🟣 Claude Code CLI | Install `@anthropic-ai/claude-code`, run `claude` to log in or set `ANTHROPIC_API_KEY` in `.env`, set `ai.backend: claude`, and configure `ai.claude_model` plus `ai.claude_fast_model`. This project does not call Anthropic's native API directly. |
| 💎 Gemini CLI | Install `@google/gemini-cli`, sign in with `gemini`, and set `ai.backend: gemini`. |
| 🟢 Codex CLI | Install `@openai/codex`, sign in with `codex login`, and set `ai.backend: codex`. |
| 🔎 Google Jobs via SerpApi | Get a key from [SerpApi API key management](https://serpapi.com/manage-api-key), set `SERPAPI_API_KEY` in `.env`, and set `search.google_jobs_provider: serpapi` in `settings/job-search.yaml`. This is separate from the AI backend. |

Claude CLI authentication is not the same as configuring an API-compatible provider. Do not put a
native Anthropic API key in `AI_API_KEY` unless the configured `ai.api_base` is an
OpenAI-compatible `/chat/completions` endpoint. See the [AI credentials guide](./docs/resume-and-ai.md).

### 4. 👤 Import and verify your profile

Save your LinkedIn profile as a PDF, then run:

```powershell
.\jb init "$HOME\Downloads\Profile.pdf"
.\jb complete
```

Review `settings/profile.yaml` and the files under `settings/` for accurate contact details, job
titles, skills, search terms, and application answers. Fresher search defaults to a maximum of
1 year and excludes senior-level titles; the full job description is checked before resume work.
Search keywords default to role titles in your profile. Set your home country in
`settings/country-settings.yaml` and list countries where you currently have work authorization in
`settings/visa-status.yaml`. Without matching authorization, only explicitly remote listings with
no detected local-residence or work-authorization requirement are eligible.
Setup creates default settings on each PC; import the profile again with `jb init` and securely
transfer your private `.env` and personal YAML settings if you want the same configuration. Personal
profile, answer, contact, links, and visa files are Git-ignored; do not commit them.

### 5. 🧪 Run a first search

Build a general resume or try Google Jobs discovery:

```powershell
.\jb build --role "Backend Engineer"
.\jb apply google --dry-run -n 3
.\jb apply google -n 5
```

Google `--dry-run` still queries SerpApi, but skips resume and cover-letter generation. A normal
Google run prepares documents under `output/`; review them and apply on each employer's site.

## 🧱 Architecture

| Component | Responsibility |
|---|---|
| 🖥️ `jobbot.py` | CLI commands and user-facing orchestration. |
| 🧠 `jobbot/ai.py` | Configured API or CLI model backend. |
| 👤 `jobbot/profile.py` | Profile PDF extraction, normalization, and local profile storage. |
| 🔎 `jobbot/platforms/` | Job discovery and platform-specific application flows. |
| ✍️ `jobbot/tailor.py`, `jobbot/coverletter.py` | Job-specific resume and cover-letter generation. |
| 📊 `jobbot/tracker.py` | SQLite history and macro-enabled Excel export. |
| 🧪 `tests/` | Unit and workflow tests. |

## 📊 Excel tracker and formatting macros

Raw application history is stored in the local SQLite database `data/jobs.db`; the Excel tracker
is `data/applications.xlsm`.

New workbooks put LinkedIn job, Status, Resume PDF, Note, Date, ATS score, Fit, and Job title first
(Company follows), then add a formula-driven `Duplicate job` column that flags repeated links or
title/company pairs. They freeze the LinkedIn job column and top row, and display dates in the PC's
local date format without a time zone. Workbooks include the supplied
[`FormatApplicationHistory.bas`](./macros/FormatApplicationHistory.bas) macro; `Auto_Open` applies
formatting and Edge links when Excel allows macros. The macro does not submit applications or access
the network. Run it again after tracker updates if you want to refresh formatting after rows are sorted.

Existing `.xlsx` and formatted workbook data is copied into the macro-enabled workbook on the next
tracker write; the source workbook is left unchanged. Only enable macros in a workbook you trust.

The checked-in formatting macro limits text wrapping to the used table range; earlier versions
applied formatting to entire worksheet columns, which can make Excel very slow. To benefit when
opening an older workbook in Excel, replace its embedded macro with the updated
[`FormatApplicationHistory.bas`](./macros/FormatApplicationHistory.bas). The browser dashboard below
does not run Excel or VBA macros.

The `Visualise Data` sheet provides formula-driven totals for applied jobs today, this week, and
this month, pending applications, errors/stuck jobs, and all tracked jobs. It also shows the ten
most recently tracked rows in a color-coded live feed, a seven-day application-velocity chart, a
status-mix doughnut chart, and a `Light mode`/`Dark mode` selector. The dashboard is refreshed
whenever the tracker writes to the workbook.

## 🌐 Browser application dashboard

The responsive React dashboard reads `data/applications.xlsm` directly, without opening Excel. Its
Home page explains the local application workspace and how it fits with the existing job-bot
workflow; Overview presents pipeline metrics and recent activity; Applications provides the full
workbook in searchable, sortable pages of 50 records. Job URLs and resume paths display as plain,
navigable text. Drag a column edge (or focus it and use the arrow keys) to resize columns; widths
are remembered in the browser. Click or hover a colored status badge to choose a new status.
Status edits update only the Status cell in the workbook.

After running the Python setup above, install the frontend dependencies once and start the local
development servers from the repository root:

```powershell
npm install
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). For a production build, run `npm run build`,
then `npm start` and open [http://127.0.0.1:8765](http://127.0.0.1:8765). Keep the workbook closed
in Excel when editing statuses; the dashboard detects workbook changes and reports a conflict or
lock instead of silently overwriting them.

## 🧪 Developer workflow

Activate the virtual environment created by the setup script, then run the test suite:

```powershell
.\.venv\Scripts\Activate.ps1
python -m unittest discover -s tests -v
```

On macOS/Linux, activate with `source .venv/bin/activate`. Do not commit `.env`, private profile,
contact, answer, or visa files, generated application files, or browser sessions.

## 📚 Documentation

- 🚀 [Detailed setup guide](./docs/setup-guide.md)
- 🔐 [AI backend credentials](./docs/resume-and-ai.md)
- 🔎 [Google Jobs and SerpApi](./docs/google-jobs-guide.md)
- 🛠️ [Command reference](./docs/command-reference.md)
- ⚙️ [Configuration and local data](./docs/configuration-reference.md)
- 🛡️ [Risks and troubleshooting](./docs/safety-and-troubleshooting.md)

## 📄 License

This project is distributed under the [MIT License](./LICENSE) and is intended for educational use.
