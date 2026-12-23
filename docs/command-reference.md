# 🛠️ Command reference

Run commands from the repository directory. On Windows, use `.\jb`; on macOS and Linux, use `./jb`.

## 📅 Common workflows

```powershell
.\jb                              # interactive menu
.\jb apply linkedin -n 10         # LinkedIn dry-run
.\jb apply linkedin --live -n 5   # LinkedIn live applications
.\jb apply google -n 5            # Google Jobs discovery and manual-application documents
.\jb build --url "https://wellfound.com/jobs/5387848-software-engineer"
.\jb manual linkedin -n 10        # prepare materials for offsite LinkedIn jobs
.\jb prepare --url "https://jobs.example.com/role"
.\jb apply url https://boards.greenhouse.io/example/jobs/1
.\jb tailor --url "https://jobs.example.com/role"
.\jb score my_resume.pdf --jd jd.txt
.\jb stats
.\jb history --status applied
.\jb history --refresh             # backfill job IDs and refresh Excel duplicate highlighting
.\jb clean
```

🔎 Google Jobs requires a configured SerpApi key; see the [Google Jobs guide](./google-jobs-guide.md).
The Google workflow prepares documents and never submits applications.

## 📚 Commands

| Command | Description |
|---|---|
| 📥 `init <pdf...>` | Import a LinkedIn profile PDF and optional resume PDFs into `settings/profile.yaml`. |
| 🧾 `complete` | Fill in profile or configuration details not captured in the PDFs. |
| 🏗️ `build [--role] [--url]` | Create a general resume or tailor one from a job posting URL. |
| ✍️ `tailor --jd/--url` | Tailor a resume to a job description or job page. |
| 📊 `score <resume>` | Score a PDF or TXT resume against a job description. |
| 🌐 `use-chrome [--profile]` | Copy a Chrome profile into jobbot's isolated browser profile. |
| 🔐 `login <site>` | Log in to LinkedIn, Hirist, or a supplied site URL. |
| 💼 `apply linkedin` | Discover jobs and run the LinkedIn application workflow. |
| 🔎 `apply google` | Find Google Jobs and prepare tracked manual applications. |
| 🧭 `manual linkedin` | Prepare resumes for offsite LinkedIn job applications. |
| 📄 `prepare --url <URL> [--jd <file>]` | Generate a resume and cover letter for one manual application. |
| 🧪 `apply hirist` | Use the Hirist beta workflow. |
| 🌍 `apply url <URL>` | Pre-fill an application form for a job page; you review and submit. |
| 📈 `stats` / `history` | Review application totals and job links; `history --refresh` updates IDs and duplicate-row formatting in Excel. |
| 🧹 `clean [--history] [--logout] [--all]` | Remove generated data; history and login are kept by default. |

## 🎛️ Common `apply` options

- 🔢 `-n <count>` — limit jobs handled in this run.
- 🕒 `-t <duration>` — posted-time filter such as `30m`, `1h`, `6h`, `24h`, `3d`, or `1w`
  (provider support varies; see [Google Jobs limitations](./google-jobs-guide.md#-limitations)).
- 🔑 `-k <keywords...>` — override configured search keywords.
- 📍 `-l <location>` — override the configured location.
- 🧪 `--dry-run` — discover and list results without generating application documents.
- 🚦 `--live` — explicitly enable LinkedIn/Hirist application submissions; these platforms default
  to dry-run. Google Jobs only prepares materials for manual applications and does not support `--live`.

## 📝 Examples

```powershell
.\jb apply google --dry-run -n 3
.\jb apply google -n 5
.\jb apply google "Java Developer,Backend Engineer" -n 5
.\jb apply linkedin -k "Node.js Developer" "Backend Engineer" -l "Bengaluru" -t 24h
.\jb apply linkedin --live -n 5
.\jb build --url "https://wellfound.com/jobs/5387848-software-engineer"
.\jb prepare --jd jd.txt --url "https://jobs.example.com/role"
.\jb tailor --jd jd.txt --company Acme --title "SDE 2"
```

⚠️ `--dry-run` still performs job discovery. For Google Jobs, the provider request may count
toward your SerpApi usage.
