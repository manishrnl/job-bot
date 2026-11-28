# 🛡️ Risks and troubleshooting

## ⚠️ Risks

- 🔗 LinkedIn's Terms of Service forbid automation, so automated activity can restrict your account.
  Use the tool at your own risk; higher volumes and continuous runs increase risk.
- 🔎 Google may rate-limit direct search requests or change its Jobs markup. The Google route only
  discovers jobs and prepares documents; it does not submit applications. See the [Google Jobs guide](./google-jobs-guide.md).
- 🔐 `use-chrome` copies browser data, including logins, into `data/browser_profile/`. Prefer a
  browser profile used only for job sites.
- 🧩 Site markup can change. If a browser workflow cannot complete, jobbot may save local recovery
  data under `data/drafts/` and debugging captures under `data/debug/`.
- 🔑 Keep API keys and personal information out of Git, screenshots, and shared logs.

## 🧰 Troubleshooting

| Problem | Fix |
|---|---|
| 🧠 `No AI CLI found` | Install and log in to a CLI backend, or configure the API backend. |
| 🔐 `Not logged in` | Run `.\jb login linkedin`; the session is stored locally. |
| 🌐 Chrome profile copied but still logged out | Select the correct signed-in profile with `.\jb use-chrome`, or use `.\jb login linkedin`. |
| 🔎 Google automated-traffic challenge | Verify `search.google_jobs_provider: serpapi` and the API key under `search:` in `config.yaml`. |
| 🔑 SerpApi provider error | Check the key at [SerpApi API key management](https://serpapi.com/manage-api-key), account status, and quota. |
| 🕒 Google posted-time filter not supported | Remove `-t`; the configured SerpApi Google Jobs API does not document this filter. |
| 📭 Few jobs pass screening | Review `apply.min_fit`, `apply.min_skill_overlap`, excluded title terms, and skills. |
| 🪟 Windows says scripts are disabled | Run `powershell -ExecutionPolicy Bypass -File setup.ps1`. |
| 🐍 Windows cannot find Python | Install Python from [python.org](https://www.python.org/downloads/) and enable PATH setup. |

## 🧪 Debug files

When a supported browser workflow encounters a page issue, inspect files under `data/debug/`.
These files can contain personal or application details; do not post them publicly without removing
sensitive data.
