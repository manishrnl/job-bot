# 🚀 Setup guide

## ✅ Requirements

- 🐍 Python 3.10 or later.
- 🌐 Jobbot automation uses installed Chrome when available, with Playwright Chromium as a fallback.
  Excel LinkedIn links open in Microsoft Edge. Install Edge from
  [microsoft.com/edge/download](https://www.microsoft.com/edge/download) before using the tracker.
- 🖥️ Node.js 20.19+ or 22.12+ is required for the React dashboard.
- 🧠 Node.js 18+ is only required if you install a CLI-based AI backend.

## 📦 Install

### 🪟 Windows (PowerShell)

```powershell
git clone https://github.com/manishrnl/job-bot.git; cd jobbot
powershell -ExecutionPolicy Bypass -File setup.ps1
```

Use `.\jb` for commands on Windows.

### 🐧 macOS / Linux

```bash
git clone https://github.com/manishrnl/job-bot.git && cd jobbot
./setup.sh
```

## 🔐 Configure credentials before first run

The setup scripts install dependencies and create split settings files under `settings/`;
they also copy `.env.example` to a private root `.env` if one does not exist. Setup does not provision
external accounts or API keys. Add API credentials to `.env` and configure the AI backend before
`jb init`, since profile extraction calls AI.

- 🧠 Choose an AI backend and add its required key or CLI authentication. Follow the
  [AI backend credentials guide](./resume-and-ai.md).
- 🔎 If you plan to use Google Jobs, get a key from
  [SerpApi API key management](https://serpapi.com/manage-api-key) and configure the Google provider
  as shown in the [Google Jobs guide](./google-jobs-guide.md).
- 🔒 Keep API credentials in the ignored root `.env` file, not in YAML or `config.example.yaml`.
  The app loads those values into its runtime configuration; it does not persist them in YAML.

## 👤 Import your profile

1. 📄 In LinkedIn, open your profile, choose **More → Save to PDF**, then import it:

   ```powershell
   .\jb init "$HOME\Downloads\Profile.pdf"
   ```

   You can also include an existing resume PDF: `.\jb init Profile.pdf old_cv.pdf`.
2. 🧾 Review `settings/profile.yaml` and fill in missing or incorrect facts. Run `.\jb complete` to
   provide details the source PDFs did not contain.
3. ⚙️ Review the relevant YAML files in `settings/` for target roles, search preferences, country,
   and application settings. Personal profile, contact, answers, links, and visa YAML files are
   private and Git-ignored.
4. 🔄 On another PC, rerun setup to create default settings, import the profile again with `jb init`,
   and securely transfer `.env` if you want to reuse API credentials.
5. 🏗️ Build a general resume if you want one:

   ```powershell
   .\jb build --role "Backend Engineer"
   ```

## 🔐 LinkedIn login (optional)

For LinkedIn browser workflows, sign in to jobbot's isolated browser profile:

```powershell
.\jb login linkedin
```

Jobbot keeps its own browser profile under `data/browser_profile/`. The `use-chrome` command can
copy an existing Chrome profile; otherwise sign in with `.\jb login linkedin`. Excel job links open
in Microsoft Edge; install Edge from [microsoft.com/edge/download](https://www.microsoft.com/edge/download)
if it is not already installed.

## 🔎 Google Jobs setup

Google Jobs search requires a SerpApi API key. Follow the [Google Jobs guide](./google-jobs-guide.md)
before running `.\jb apply google`.

## 🌐 Browser application dashboard

The local React dashboard displays data from `data/applications.xlsm` without launching Excel or
running its macros. Home explains the workspace, Overview shows pipeline metrics, and Applications
offers searchable, sortable pages of 50 workbook records. Job URLs and resume paths display as
plain, navigable text. Resize columns by dragging their header edges; widths are remembered in the
browser. Click or hover a colored status badge to choose a new value. Keep the workbook closed in
Excel while changing statuses.

From the repository root, install the frontend dependencies and start both local servers:

```powershell
npm install
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). For production, run `npm run build`, then
`npm start` and open [http://127.0.0.1:8765](http://127.0.0.1:8765).

## 🧭 Next steps

- 🛠️ Browse the [command reference](./command-reference.md).
- ✍️ Learn about [resume generation and AI backends](./resume-and-ai.md).
- 🗂️ Check the [configuration reference](./configuration-reference.md).
