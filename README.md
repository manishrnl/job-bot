# 🤖 JOB-BOT

For the complete job-search implementation guide, including React, Spring Boot, CLI, LinkedIn,
Google, URL, PDF, and tracking flows, see
[How-job-search-works.md](./How-job-search-works.md).

**A profile-driven job search assistant for tailored resumes, application preparation, and tracking.**

jobbot imports a candidate profile, discovers matching jobs, tailors application materials to each
job description, and maintains local application history. LinkedIn workflows include browser-based
application support. Google Jobs is a discovery and document-preparation workflow; the user submits
applications on employer sites.

> ⚠️ Review [risks and troubleshooting](./docs/safety-and-troubleshooting.md) before using any live
> application workflow.

## 🧭 Setup sequence

Complete the one-time setup below, then use the Windows launcher for the browser workspace. CLI
commands are only needed for individual terminal workflows such as importing a profile or building
a resume.

### 1. 🧰 Prerequisites

- 🐍 Python 3.12 or later, ☕ Java 21 JDK, Maven 3.9+, Node.js LTS, and PowerShell 7.
- 🪟 On Windows, `winget` (App Installer) and an internet connection are required for automatic
  installation. The first launch requests administrator approval to install these tools system-wide
  and configure `JAVA_HOME`, `MAVEN_HOME`, and `PATH`.
- 🧠 IntelliJ IDEA Community is installed by the Windows setup for development; it is not required
  to run the application.
- 🌐 Jobbot automation uses installed Chrome when available, with Playwright Chromium as a fallback.
  Excel LinkedIn links open in Microsoft Edge. Install Edge from
  [microsoft.com/edge/download](https://www.microsoft.com/edge/download) before using the tracker.
- 🟩 Node.js 20.19+ or 22.12+ for the dashboard/toolchain; Claude Code, Gemini CLI, or
  Codex CLI needs Node.js as well.

### 2. 📦 Install and launch

On Windows, double-click [`Launch JobBot.bat`](./Launch%20JobBot.bat). On first run it installs
missing system tools with `winget`, downloads and verifies Maven from Apache, creates `.venv`,
installs `requirements.txt` and Playwright Chromium, creates `.env` and private YAML files under
`settings/`, installs React dependencies, then starts the Spring Boot and React services and opens
the dashboard. Subsequent runs reuse the installed tools and project dependencies.

**Windows (PowerShell):**

```powershell
git clone https://github.com/manishrnl/job-bot.git
cd job-bot
powershell -ExecutionPolicy Bypass -File setup.ps1 -Launch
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
.\jb build --url "https://wellfound.com/jobs/5387848-software-engineer"
.\jb apply google --dry-run -n 3
.\jb apply google -n 5
.\jb apply linkedin --live -n 5
```

Google `--dry-run` still queries SerpApi, but skips resume and cover-letter generation. A normal
Google run prepares documents under `output/`; review them and apply on each employer's site.
Google Jobs never submits applications. LinkedIn and Hirist default to dry-run from the CLI;
pass `--live` to enable submissions. A build run with `--url` reads the job description and tailors
a resume for that role.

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
It also removes rows whose `Resume PDF` value is exactly `N/A` when the workbook opens. To remove
such rows immediately when entered or pasted, import the `.bas` file and paste the event code from
[`ApplicationsWorksheetChange.txt`](./macros/ApplicationsWorksheetChange.txt) into the `Applications`
worksheet code module in the VBA editor. Save the workbook as `.xlsm` and enable macros; formulas
that recalculate to `N/A` do not trigger Excel's worksheet-change event.
The dashboard's `/api/applications` response also omits whole rows with an exact `N/A` resume value;
this API filter does not delete or modify the source workbook.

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

## 🌐 Local JobBot browser workspace

On Windows, after the one-time prerequisites are configured, just double-click
[`Launch JobBot.bat`](./Launch%20JobBot.bat). It creates `.env` and default private `settings/` files
if they are missing, starts Spring Boot and React in named tabs in one Windows Terminal window, and
opens the workspace in your default browser. It reuses installed dependencies and does not install
or update packages. You still need to add any required credentials to `.env`. On first launch,
create the JobBot account shown in the browser (one account per configured PostgreSQL database).
The frontend and backend bind to `127.0.0.1`; the database may be remote. Spring Boot loads
`DATABASE-URL`, `DATABASE-USERNAME`, and `DATABASE-PASSWORD` from the ignored root `.env` file
(underscore-form names are also
supported) and converts a `postgresql://` URL to JDBC format. The password is BCrypt-hashed by the
backend before storage. Use **Settings → Stop local services** to close the dashboard and any
Python API it started; an API that was already running is left untouched.

The workspace includes Home, Overview, Applications, and Bot Studio:

- Applications shows all workbook columns in searchable, sortable pages of 50 records. Global
  search filters records as you type. Job URLs and resume paths are navigable text; resize columns
  by dragging their edges. Status edits are written to `data/applications.xlsm`.
- Bot Studio exposes curated controls for LinkedIn search/apply, Google Jobs discovery/document
  preparation, resume generation, and LinkedIn sign-in. It does not expose a terminal or arbitrary
  shell commands. Leave task fields blank to use values from `settings/job-search.yaml`,
  `settings/application-settings.yaml`, and the saved profile; entered values override them for
  that run. The live console colors log levels, follows output, and supports resizing and text-size
  controls. LinkedIn submissions default to dry-run and require a separate confirmation for live
  submissions.
- Spring Boot handles local signup/login, task orchestration, and the browser UI. The existing
  Python CLI and workbook API remain responsible for bot workflows and macro-safe `.xlsm` updates;
  Python source files are not changed by the dashboard integration.

For frontend development, install dependencies once, then start Spring Boot and Vite in separate
terminals from the repository root:

```powershell
npm install --prefix frontend-react-web-pages
```

In **Terminal 1**:

```powershell
mvn -f backend-spring\pom.xml spring-boot:run
```

In **Terminal 2**:

```powershell
npm --prefix frontend-react-web-pages run dev
```

The commands above are for frontend development. For normal Windows use, launch the workspace with
[`Launch JobBot.bat`](./Launch%20JobBot.bat); Windows Terminal, Java, Maven, Node.js, the Python
virtual environment, and frontend dependencies must already be configured.

The Vite page is at [http://127.0.0.1:5173](http://127.0.0.1:5173) and proxies API requests to
Spring Boot at `http://127.0.0.1:8080`. Keep the workbook closed in Excel while editing statuses;
the Python API detects workbook changes and reports a conflict or lock instead of silently
overwriting them. Logs are written to the ignored `output/dashboard/` folder.

## 🧪 Developer workflow

Activate the virtual environment created by the setup script, then run the test suite:

```powershell
.\.venv\Scripts\Activate.ps1
python -m unittest discover -s tests -v
mvn -f backend-spring\pom.xml test
npm --prefix frontend-react-web-pages run build
```

On macOS/Linux, activate with `source .venv/bin/activate`. Do not commit `.env`, private profile,
contact, answer, or visa files, generated application files, or browser sessions.

## 📚 Documentation

- 📚 [Documentation index](./docs/README.md)
- 🧭 [How Job Search Works](./How-job-search-works.md)
- 🚀 [Detailed setup guide](./docs/setup-guide.md)
- 🔐 [AI backend credentials](./docs/resume-and-ai.md)
- 🔎 [Google Jobs and SerpApi](./docs/google-jobs-guide.md)
- 🛠️ [Command reference](./docs/command-reference.md)
- ⚙️ [Configuration and local data](./docs/configuration-reference.md)
- 🛡️ [Risks and troubleshooting](./docs/safety-and-troubleshooting.md)
- 💼 [LinkedIn search and apply](./docs/how-linkedin-job-search.md)
- 🔎 [Google Jobs implementation](./docs/how-google-job-search.md)
- 🔗 [URL and manual workflows](./docs/how-url-and-manual-workflows.md)
- 🖥️ [Dashboard task routing](./docs/how-dashboard-task-routing.md)

## 📄 License

This project is distributed under the [MIT License](./LICENSE) and is intended for educational use.
