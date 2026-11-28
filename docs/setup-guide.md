# 🚀 Setup guide

## ✅ Requirements

- 🐍 Python 3.10 or later.
- 🌐 Jobbot automation uses installed Chrome when available, with Playwright Chromium as a fallback.
  Excel job links are standard HTTPS links and open through your system's default browser.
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

The setup scripts install dependencies and create `config.yaml`; they do not provision external
accounts or API keys. Configure the AI backend before `jb init`, since profile extraction calls AI.

- 🧠 Choose an AI backend and add its required key or CLI authentication. Follow the
  [AI backend credentials guide](./resume-and-ai.md).
- 🔎 If you plan to use Google Jobs, get a key from
  [SerpApi API key management](https://serpapi.com/manage-api-key) and configure the Google provider
  as shown in the [Google Jobs guide](./google-jobs-guide.md).
- 🔒 Keep credentials in the Git-ignored `config.yaml` or the supported environment variables.
  Never add real credentials to `config.example.yaml`.

## 👤 Import your profile

1. 📄 In LinkedIn, open your profile, choose **More → Save to PDF**, then import it:

   ```powershell
   .\jb init "$HOME\Downloads\Profile.pdf"
   ```

   You can also include an existing resume PDF: `.\jb init Profile.pdf old_cv.pdf`.
2. 🧾 Review `data/profile.json` and fill in missing or incorrect facts. Run `.\jb complete` to
   provide details the source PDFs did not contain.
3. ⚙️ Review `config.yaml` for your contact details, job titles, location, and application answers.
   The file is local and Git-ignored.
4. 🏗️ Build a general resume if you want one:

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
in the browser configured as your system default.

## 🔎 Google Jobs setup

Google Jobs search requires a SerpApi API key. Follow the [Google Jobs guide](./google-jobs-guide.md)
before running `.\jb apply google`.

## 🧭 Next steps

- 🛠️ Browse the [command reference](./command-reference.md).
- ✍️ Learn about [resume generation and AI backends](./resume-and-ai.md).
- 🗂️ Check the [configuration reference](./configuration-reference.md).
