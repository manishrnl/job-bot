# 🚀 Setup guide

This guide takes a clean checkout through setup, profile import, the first search, and browser
dashboard launch. See [How Job Search Works](../How-job-search-works.md) for the implementation
path.

## ✅ Requirements

- 🪟 Windows first-run setup requires `winget` (App Installer), an internet connection, and
  administrator approval to install the system-wide toolchain and update `JAVA_HOME`, `MAVEN_HOME`,
  and `PATH`.
- 🐍 Python 3.12 or later, ☕ Java 21 JDK, Maven 3.9+, Node.js LTS, and PowerShell 7 are installed
  automatically by the Windows launcher when missing. IntelliJ IDEA Community is also installed
  for development.
- 🌐 Jobbot automation uses installed Chrome when available, with Playwright Chromium as a fallback.
  Excel LinkedIn links open in Microsoft Edge. Install Edge from
  [microsoft.com/edge/download](https://www.microsoft.com/edge/download) before using the tracker.
- 🧠 Node.js 20.19+ or 22.12+ is required by the dashboard/toolchain setup. Claude, Gemini, or
  Codex CLI backends also require a compatible Node.js installation.

## 📦 Install

### 🪟 Windows first run

```powershell
git clone https://github.com/manishrnl/job-bot.git
cd job-bot
& ".\Launch JobBot.bat"
```

The first launch provisions missing tools through `winget` (Maven is downloaded from Apache and
SHA-512 verified), installs Python and frontend dependencies, creates `.env` and private YAML files
in `settings/`, starts the dashboard, waits for it to become healthy, and opens it. It asks for
administrator approval only when system-wide installation or environment-variable updates are
needed. To prepare the project without starting the services, run
`powershell -ExecutionPolicy Bypass -File setup.ps1`.

`Launch JobBot.bat` is the recommended one-click Windows entry point. It calls
`setup.ps1 -Launch`, which can install or update system tools, prepare dependencies, start the
dashboard, and open it.

Use `Start JobBot.cmd` to run setup and startup separately. It calls `setup.ps1` and
`scripts/start-dashboard.ps1` in sequence. Use `.\jb` for terminal commands on Windows.

### 🐧 macOS / Linux

```bash
git clone https://github.com/manishrnl/job-bot.git && cd job-bot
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

## 🌐 Local JobBot browser workspace

On Windows, double-click `Start JobBot.cmd`. On first use, the launcher builds the React and Spring
Boot applications, starts the Python workbook API, and opens Microsoft Edge (or the default browser
if Edge is unavailable). Create your JobBot account in the browser. The app and APIs bind only to
`127.0.0.1`. Signup creates the one JobBot account in the configured PostgreSQL database; the
database may be remote. Spring Boot loads `DATABASE-URL`, `DATABASE-USERNAME`, and
`DATABASE-PASSWORD` from the ignored root `.env` file (underscore-form names are also supported)
and converts `postgresql://` URLs to JDBC format. Passwords are BCrypt-hashed before storage. To
close the backend and its Python API, choose
**Settings → Stop local services** in the workspace. A Python API that was already running before
the dashboard started is left untouched.

The browser includes:

- **Overview:** application pipeline counts and recent workbook activity.
- **Applications:** searchable, sortable pages of 50 rows, search-as-you-type, navigable
  job/resume links, resizable columns, and Status edits saved through the existing Python workbook
  API.
- **Bot Studio:** browser forms for LinkedIn search/apply, Google Jobs discovery/document
  preparation, resume generation, and LinkedIn sign-in. Blank fields use saved search, application,
  and profile settings; entered values override those settings for one run. LinkedIn defaults to
  dry-run; live application submission requires an explicit confirmation. The live console colors
  log levels and can be resized, enlarged, and scrolled to the latest output.
- **Settings:** change your password, update your profile picture, and manage local services.

Spring Boot provides the local login/session layer, frontend hosting, and allowlisted task runner.
Python remains responsible for bot commands and `.xlsm` workbook reads/writes; no Python source
files need to be changed. Keep the workbook closed in Excel while editing statuses. Logs are saved
under the ignored `output/dashboard/` folder.

For frontend development only, install frontend dependencies once:

```powershell
npm install --prefix frontend-react-web-pages
```

Then run the following in two separate terminals from the project root:

In **Terminal 1**:

```powershell
mvn -f backend-spring\pom.xml spring-boot:run
```

In **Terminal 2**:

```powershell
npm --prefix frontend-react-web-pages run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173); the Vite server proxies API calls to Spring
Boot on port 8080.

## 🧭 Next steps

- 🛠️ Browse the [command reference](./command-reference.md).
- ✍️ Learn about [resume generation and AI backends](./resume-and-ai.md).
- 🗂️ Check the [configuration reference](./configuration-reference.md).
- 🔎 Learn exactly how [LinkedIn](./how-linkedin-job-search.md),
  [Google](./how-google-job-search.md),
  [URL/manual](./how-url-and-manual-workflows.md), and
  [dashboard tasks](./how-dashboard-task-routing.md) work.
