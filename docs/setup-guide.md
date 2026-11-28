# 🚀 Setup guide

## ✅ Requirements

- 🐍 Python 3.10 or later.
- 🌐 Google Chrome is recommended; jobbot can use bundled Chromium for PDFs.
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

For LinkedIn browser workflows, either copy a Chrome profile or log in in jobbot's browser:

```powershell
.\jb use-chrome --profile "Default"
.\jb login linkedin
```

⚠️ `use-chrome` copies browser data, including logins. See [Risks and troubleshooting](./safety-and-troubleshooting.md).

## 🔎 Google Jobs setup

Google Jobs search requires a SerpApi API key. Follow the [Google Jobs guide](./google-jobs-guide.md)
before running `.\jb apply google`.

## 🧭 Next steps

- 🛠️ Browse the [command reference](./command-reference.md).
- ✍️ Learn about [resume generation and AI backends](./resume-and-ai.md).
- 🗂️ Check the [configuration reference](./configuration-reference.md).
