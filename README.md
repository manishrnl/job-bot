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
  Excel job links are standard HTTPS links and open through your system's default browser.
- 🟩 Node.js 18+ only if you plan to use Claude Code, Gemini CLI, or Codex CLI.

### 2. 📦 Install dependencies

Clone the repository, enter the project directory, and run the platform setup script. It creates
`.venv`, installs packages from `requirements.txt`, installs Chromium for Playwright, and creates
`config.yaml` from the example if needed.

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

Edit `config.yaml` after setup. Credentials are provider-specific; choose an AI backend and
configure its authentication before `jb init`, because profile extraction uses AI.

| Provider | Authentication and configuration |
|---|---|
| ☁️ OpenAI-compatible API | Set `ai.backend: api`, `ai.api_key`, `ai.api_base`, and `ai.api_model`. The API key may alternatively be supplied through `AI_API_KEY` or `OPENAI_API_KEY`. |
| 🟣 Claude Code CLI | Install `@anthropic-ai/claude-code`, run `claude` to log in or provide `ANTHROPIC_API_KEY`, set `ai.backend: claude`, and configure `ai.claude_model` plus `ai.claude_fast_model`. This project does not call Anthropic's native API directly. |
| 💎 Gemini CLI | Install `@google/gemini-cli`, sign in with `gemini`, and set `ai.backend: gemini`. |
| 🟢 Codex CLI | Install `@openai/codex`, sign in with `codex login`, and set `ai.backend: codex`. |
| 🦙 Ollama | Install Ollama, download a local model, and set `ai.backend: ollama` plus `ai.ollama_model`. |
| 🔎 Google Jobs via SerpApi | Get a key from [SerpApi API key management](https://serpapi.com/manage-api-key), then set `search.google_jobs_provider: serpapi` and `search.google_jobs_api_key`. This is separate from the AI backend. |

Claude CLI authentication is not the same as configuring an API-compatible provider. Do not put an
Anthropic API key into `ai.api_key` unless the configured `ai.api_base` is an OpenAI-compatible
`/chat/completions` endpoint. See the [AI credentials guide](./docs/resume-and-ai.md).

### 4. 👤 Import and verify your profile

Save your LinkedIn profile as a PDF, then run:

```powershell
.\jb init "$HOME\Downloads\Profile.pdf"
.\jb complete
```

Review `data/profile.json` and `config.yaml` for accurate contact details, job titles, skills,
location, and form answers. These files are local and Git-ignored.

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

The tracker writes application history to `data/applications.xlsm`. New workbooks include the VBA
formatters from [`macros/`](./macros/) and are not styled by Python. Open the workbook in Excel and
run **FormatApplicationHistory** from the Macro dialog (Alt+F8) to format jobbot's tracker layout.
**FormatColumnBVisuals** is provided for workbooks whose status and score columns are B, F, and G.
The macros only format cells; they do not submit applications or access the network.
Run the matching macro again after tracker updates to refresh the formatting after rows are sorted.

Existing `.xlsx` and formatted workbook data is copied into the macro-enabled workbook on the next
tracker write; the source workbook is left unchanged. Only enable macros in a workbook you trust.

## 🧪 Developer workflow

Activate the virtual environment created by the setup script, then run the test suite:

```powershell
.\.venv\Scripts\Activate.ps1
python -m unittest discover -s tests -v
```

On macOS/Linux, activate with `source .venv/bin/activate`. Do not commit `config.yaml`, candidate
profiles, generated application files, or browser sessions.

## 📚 Documentation

- 🚀 [Detailed setup guide](./docs/setup-guide.md)
- 🔐 [AI backend credentials](./docs/resume-and-ai.md)
- 🔎 [Google Jobs and SerpApi](./docs/google-jobs-guide.md)
- 🛠️ [Command reference](./docs/command-reference.md)
- ⚙️ [Configuration and local data](./docs/configuration-reference.md)
- 🛡️ [Risks and troubleshooting](./docs/safety-and-troubleshooting.md)

## 📄 License

This project is distributed under the [MIT License](./LICENSE) and is intended for educational use.
