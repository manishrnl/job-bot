# 🛡️ Risks and troubleshooting

Use this guide before running a live application workflow. For exact implementation details, read
[How Job Search Works](../How-job-search-works.md).

## ✅ Preflight checklist

Before a first run:

1. 🔐 Add the required AI credential or authenticate its CLI.
2. 🧑‍💼 Verify `settings/profile.yaml`.
3. 🔎 Verify `settings/job-search.yaml`.
4. 🛂 Verify `settings/country-settings.yaml` and `settings/visa-status.yaml`.
5. 📝 Verify `settings/answers.yaml`.
6. 🎯 Verify limits and thresholds in `settings/application-settings.yaml`.
7. 🌐 For LinkedIn, run `.\jb login linkedin`.
8. 🧪 Start with `--dry-run`.
9. 📊 Keep `data/applications.xlsm` closed while editing status values.

Example verification sequence:

```powershell
.\jb stats
.\jb apply google --dry-run -n 3
.\jb apply linkedin -n 3
.\jb apply linkedin --live -n 1
```

## ⚠️ Risks

- 🔗 LinkedIn's Terms of Service forbid automation, so automated activity can restrict your account.
  Use the tool at your own risk; higher volumes and continuous runs increase risk.
- 🔎 Google may rate-limit direct search requests or change its Jobs markup. The Google route only
  discovers jobs and prepares documents; it does not submit applications. See the [Google Jobs guide](./google-jobs-guide.md).
- 🔐 Browser sign-ins are stored in jobbot's isolated `data/browser_profile/`. Automation uses
  installed Chrome when available and falls back to Playwright Chromium.
- 📊 Generated Excel history is `.xlsm` and contains local VBA formatting macros. Review the
  workbook before enabling macros; the formatters only change cell appearance.
- 🧩 Site markup can change. If a browser workflow cannot complete, jobbot may save local recovery
  data under `data/drafts/` and debugging captures under `data/debug/`.
- 🔑 Keep API keys and personal information out of Git, screenshots, and shared logs.

## 🧰 Troubleshooting

| Problem | Fix |
|---|---|
| 🧠 `No AI CLI found` | Install and log in to a CLI backend, or configure the API backend. |
| ⏳ LinkedIn run appears idle | Timestamped logs show search, AI, browser, and Excel-sync stages. AI calls can each wait up to `ai.timeout` seconds; LinkedIn requests retry according to `search.request_timeout_seconds` and `search.request_retries`. |
| 🔐 `Not logged in` | Run `.\jb login linkedin`; the session is stored locally. |
| 🌐 Browser login is missing | Run `.\jb login linkedin` to sign in to jobbot's isolated browser profile, or use `.\jb use-chrome` to import a Chrome profile. |
| 📊 Excel formatting is missing or out of date | Open the `.xlsm` in Excel and run `Auto_Open` from the Macro dialog (Alt+F8) to apply the supplied formatter. |
| 🌐 Excel LinkedIn links do not open | Install [Microsoft Edge](https://www.microsoft.com/edge/download); tracker links use the Edge protocol. |
| 🔎 Google automated-traffic challenge | Verify `search.google_jobs_provider: serpapi` in `settings/job-search.yaml` and `SERPAPI_API_KEY` in `.env`. |
| 🔑 SerpApi provider error | Check the key at [SerpApi API key management](https://serpapi.com/manage-api-key), account status, and quota. |
| 🕒 Google posted-time filter not supported | Remove `-t`; the configured SerpApi Google Jobs API does not document this filter. |
| 📭 Few jobs pass screening | Review `search.experience_level`, `search.max_required_experience_years`, country/visa settings, allowed work modes, required skills, and `apply.min_fit`. |
| 🪟 Windows says scripts are disabled | Run `powershell -ExecutionPolicy Bypass -File setup.ps1`. |
| 🐍 Windows cannot find Python | Install Python from [python.org](https://www.python.org/downloads/) and enable PATH setup. |

### 🔐 Login problems

Run:

```powershell
.\jb login linkedin
```

If a Chrome profile is already logged in, use:

```powershell
.\jb use-chrome --profile "Default"
```

The bot's browser data is stored under `data/browser_profile/`. Do not copy private browser folders
into Git or source archives.

### 🤖 AI backend problems

Check:

- `settings/ai.yaml` for `ai.backend`.
- The root `.env` for the matching key or `ANTHROPIC_API_KEY`.
- CLI login for Claude, Gemini, or Codex.
- `ai.timeout` if calls time out.
- The [resume and AI guide](./resume-and-ai.md).

For API mode, verify that `ai.api_base` points to an OpenAI-compatible chat-completions provider.

### 🔎 Job discovery problems

If Google finds no jobs:

1. Try a broader keyword.
2. Try a configured location.
3. Check SerpApi credentials.
4. Remove a posted-time filter if using SerpApi.
5. Confirm the provider is `serpapi` or that direct public search is not challenged.

If LinkedIn finds no jobs:

1. Check that the LinkedIn session is healthy.
2. Try a broader keyword.
3. Remove a short posted-time filter.
4. Check `search.remote_only`.
5. Check duplicate tracking in `data/jobs.db`.

Read [LinkedIn Job Search](./how-linkedin-job-search.md) and
[Google Job Search](./how-google-job-search.md).

### 📄 Resume or page-extraction problems

If a URL cannot be read:

- Use `jb prepare --jd jd.txt --url <URL>` with a local JD.
- Use `jb build --url <URL>` for a structured or browser-readable page.
- Save a public job description locally and pass it to `--jd`.
- Inspect the original page for login requirements or bot blocking.

The extractor is [../jobbot/jobpage.py](../jobbot/jobpage.py).

### 📊 Workbook problems

Raw history is in `data/jobs.db`. The workbook is `data/applications.xlsm`.

If Spring cannot read or update the workbook:

1. Close Excel.
2. Check `output/dashboard/python-api.log`.
3. Check `output/dashboard/spring-boot.log`.
4. Retry the dashboard after the Python API becomes healthy.

Status updates are handled through
[../jobbot/dashboard_data.py](../jobbot/dashboard_data.py) and
[../jobbot/web.py](../jobbot/web.py).

## 🧪 Debug files

When a supported browser workflow encounters a page issue, inspect files under `data/debug/`.
These files can contain personal or application details; do not post them publicly without removing
sensitive data.

Also inspect:

- `output/dashboard/python-api.log`
- `output/dashboard/spring-boot.log`
- `output/dashboard/spring-boot-error.log`
- `data/debug/`
- `data/drafts/`

Remove credentials and personal details before sharing a screenshot or log.
