# 🛡️ Risks and troubleshooting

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

## 🧪 Debug files

When a supported browser workflow encounters a page issue, inspect files under `data/debug/`.
These files can contain personal or application details; do not post them publicly without removing
sensitive data.
