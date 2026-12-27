# 🤖 How Job Search Works

This document explains the complete job-search system in this repository: where a request starts,
how it moves through the React frontend and Spring Boot backend, how Python discovers jobs, how
material is generated, and where links are saved.

All paths below are relative to the repository root.

## 📚 Documentation map

| Topic | Detailed document |
|---|---|
| LinkedIn discovery, Easy Apply, dry-run, live apply, and offsite/manual mode | [docs/how-linkedin-job-search.md](./docs/how-linkedin-job-search.md) |
| Direct Google search and SerpApi Google Jobs | [docs/how-google-job-search.md](./docs/how-google-job-search.md) |
| `build --url`, `tailor --url`, `prepare --url`, and generic URL applications | [docs/how-url-and-manual-workflows.md](./docs/how-url-and-manual-workflows.md) |
| React page, Spring task API, process runner, Python API, and tracker | [docs/how-dashboard-task-routing.md](./docs/how-dashboard-task-routing.md) |
| Original Google provider setup | [docs/google-jobs-guide.md](./docs/google-jobs-guide.md) |
| Command syntax | [docs/command-reference.md](./docs/command-reference.md) |

## 🧱 High-level architecture

There are two supported entry paths:

1. **Terminal entry:** `jb` or `.\jb` invokes `jobbot.py`, which dispatches to a command function.
2. **Browser entry:** React sends `/api/tasks` to Spring Boot; Spring starts `jobbot.py` as a local
   Python process and streams its console output back to the browser.

```text
React (frontend)
  -> Spring Boot (backend-spring)
  -> jobbot.py
  -> platform and job-description modules
  -> tailor / coverletter / render
  -> tracker
  -> SQLite and data/applications.xlsm
```

The browser and terminal paths ultimately use the same Python workflow code. They do not maintain
separate LinkedIn or Google job-search implementations.

## 🔄 Request flow

### 🖥️ 1. Frontend

The React route table is in
[frontend-react-web-pages/src/App.tsx](./frontend-react-web-pages/src/App.tsx). The Bot Studio route
is `/jobbot` and uses [frontend-react-web-pages/src/pages/JobBotPage.jsx](./frontend-react-web-pages/src/pages/JobBotPage.jsx).

The page offers:

- Scrape Jobs from LinkedIn
- LinkedIn apply
- Scrape jobs from Google
- Build a targeted resume from a job URL
- Sign in to LinkedIn

The form calls `startTask(...)` in
[frontend-react-web-pages/src/api.ts](./frontend-react-web-pages/src/api.ts). That function sends a
JSON `POST` to `/api/tasks`:

```json
{
  "action": "GOOGLE_JOBS",
  "keywords": "Python Developer",
  "url": "",
  "location": "India",
  "limit": 2,
  "posted": "",
  "dryRun": true,
  "confirmSubmission": false
}
```

The browser page is only a controlled interface. It does not create direct Google or LinkedIn
requests and does not expose arbitrary shell commands.

### ☕ 2. Spring task validation

The matching HTTP controller is
[backend-spring/src/main/java/com/jobbot/dashboard/controller/JobTaskController.java](./backend-spring/src/main/java/com/jobbot/dashboard/controller/JobTaskController.java).
It accepts `JobTaskRequest`, defined in
[backend-spring/src/main/java/com/jobbot/dashboard/dto/JobTaskRequest.java](./backend-spring/src/main/java/com/jobbot/dashboard/dto/JobTaskRequest.java).

Supported actions come from
[backend-spring/src/main/java/com/jobbot/dashboard/tasks/JobAction.java](./backend-spring/src/main/java/com/jobbot/dashboard/tasks/JobAction.java):

- `LINKEDIN_SEARCH`
- `LINKEDIN_APPLY`
- `GOOGLE_JOBS`
- `BUILD_RESUME`
- `LINKEDIN_LOGIN`

The converter is
[backend-spring/src/main/java/com/jobbot/dashboard/tasks/JobCommandBuilder.java](./backend-spring/src/main/java/com/jobbot/dashboard/tasks/JobCommandBuilder.java).
It:

- Validates job URLs.
- Splits comma-separated frontend keywords.
- Converts the action to the CLI form used by `jobbot.py`.
- Validates live LinkedIn confirmation.
- Rejects job URLs entered as Google keywords.
- Adds `--dry-run`, `--live`, `--keywords`, `--location`, `--limit`, or `--posted`.

Examples of generated CLI commands:

```text
GOOGLE_JOBS, dryRun=true, limit=2
-> python jobbot.py apply google --limit 2 --dry-run

LinkedIn live apply
-> python jobbot.py apply linkedin --limit 5 --live

BUILD_RESUME
-> python jobbot.py build --url "https://example.com/careers/role"
```

The task runner is
[backend-spring/src/main/java/com/jobbot/dashboard/service/JobTaskService.java](./backend-spring/src/main/java/com/jobbot/dashboard/service/JobTaskService.java).
It starts one process at a time, captures merged stdout/stderr, retains recent task history in
memory, supports cancellation, and sends status/log snapshots to the frontend.

### ⌨️ 3. Terminal dispatch

The main entry point is [jobbot.py](./jobbot.py). It creates the `argparse` command tree and maps
subcommands to functions such as:

- `cmd_apply`
- `cmd_build`
- `cmd_manual`
- `cmd_prepare`
- `cmd_tailor`

The CLI applies this common precedence:

1. Explicit CLI or browser-run fields.
2. Values in `settings/job-search.yaml`.
3. Values in `settings/application-settings.yaml`.
4. Saved profile values.

`cmd_apply`:

- Reads the profile through [jobbot/profile.py](./jobbot/profile.py).
- Reads configured keywords and location.
- Uses the `--limit` value or `settings/application-settings.yaml`'s `apply.max_per_run`.
- Applies the `posted` filter only when supported.
- Dispatches to LinkedIn, Google, Hirist, or a direct URL workflow.

The parser and dispatch are in [jobbot.py](./jobbot.py).

## 🔎 Job discovery

### 💼 LinkedIn

[jobbot/platforms/linkedin_public.py](./jobbot/platforms/linkedin_public.py) sends public guest
search requests, parses job cards, creates LinkedIn URLs, fetches public job details, and detects
whether an Easy Apply marker exists.

[jobbot/platforms/linkedin.py](./jobbot/platforms/linkedin.py) uses the saved Chrome session,
prepares a resume, opens the LinkedIn Easy Apply flow, and either fills the form or records a
manual/offsite result.

LinkedIn has a dry-run safety model:

- Terminal LinkedIn runs are dry-run unless `--live` is supplied.
- Browser LinkedIn actions default to dry-run.
- Live submission requires `confirmSubmission=true` in the browser request.
- `--dry-run` still searches and prepares application work.

See [docs/how-linkedin-job-search.md](./docs/how-linkedin-job-search.md).

### 🔎 Google Jobs

[jobbot/platforms/google_jobs.py](./jobbot/platforms/google_jobs.py) orchestrates Google discovery,
qualification, resume generation, cover-letter generation, and tracking.

[jobbot/platforms/public_search.py](./jobbot/platforms/public_search.py) provides two providers:

**Direct Google provider**

1. Builds `https://www.google.com/search?...&udm=8`.
2. Fetches public HTML or renders it with Playwright.
3. Parses Google Job cards.
4. Extracts employer URLs.
5. Removes Google redirect wrappers.

**SerpApi Google Jobs provider**

1. Reads `SERPAPI_API_KEY` from the ignored root `.env`.
2. Calls SerpApi's `google_jobs` engine.
3. Reads `apply_options`.
4. Keeps only external `http` or `https` application URLs.

Google Jobs never submits applications. Normal runs generate documents for manual application.

See [docs/how-google-job-search.md](./docs/how-google-job-search.md).

### 🔗 One URL

[jobbot/jobpage.py](./jobbot/jobpage.py) fetches and extracts a public job page. It handles LinkedIn
job pages, JSON-LD `JobPosting` data, Open Graph metadata, page titles, and body text.

Use:

- `jb build --url ...` for a targeted master/resume workflow.
- `jb tailor --url ...` for a browser-read resume only.
- `jb prepare --url ...` for a resume plus cover letter and tracker row.
- `jb apply url <URL>` for the generic browser form-filling workflow.

See [docs/how-url-and-manual-workflows.md](./docs/how-url-and-manual-workflows.md).

## 🔗 URL generation

### 💼 LinkedIn

LinkedIn search creates:

```text
https://www.linkedin.com/jobs/view/<job-id>/
```

The job ID is parsed from LinkedIn guest-search HTML. The URL is passed to the tracker and
application modules unchanged.

### 🌐 Google direct

Google search first creates a search URL:

```text
https://www.google.com/search?q=<encoded+query>&udm=8&hl=en&num=10
```

It then extracts a card's external application link. A Google redirect such as
`https://www.google.com/aclk?adurl=https://employer.example/jobs/123` is resolved to the external
employer URL by `_google_external_url()` in
[jobbot/platforms/public_search.py](./jobbot/platforms/public_search.py).

### ☁️ SerpApi

SerpApi returns structured `apply_options` entries. `google_jobs_api_search()` in
[jobbot/platforms/public_search.py](./jobbot/platforms/public_search.py) checks each link with
`_google_external_url()` and yields only an external URL.

### 🏢 Generic public pages

`extract()` in [jobbot/jobpage.py](./jobbot/jobpage.py) follows the employer page and may return
the final URL after HTTP redirects. For LinkedIn, it extracts the numeric job ID and uses
LinkedIn-specific public details.

## ✅ Qualification and filtering

Before a tailored resume is generated, the Python code checks:

- Excluded companies.
- Target country and visa/work-authorisation settings.
- Employment type.
- Minimum skill overlap.
- Job fit.
- ATS match score.
- Minimum thresholds from `settings/application-settings.yaml`.

The implementation is split across:

- [jobbot/platforms/linkedin.py](./jobbot/platforms/linkedin.py)
- [jobbot/platforms/google_jobs.py](./jobbot/platforms/google_jobs.py)
- [jobbot/tailor.py](./jobbot/tailor.py)
- [jobbot/ats.py](./jobbot/ats.py)
- [jobbot/config.py](./jobbot/config.py)

Skipped or low-fit jobs can still be tracked. They are not automatically submitted.

## ✍️ Resume and cover-letter generation

The normal preparation pipeline is:

1. Load profile from [jobbot/profile.py](./jobbot/profile.py).
2. Extract job description with [jobbot/jobpage.py](./jobbot/jobpage.py), LinkedIn, Google, or supplied
   JD text.
3. Tailor the resume with [jobbot/tailor.py](./jobbot/tailor.py).
4. Write a cover letter with [jobbot/coverletter.py](./jobbot/coverletter.py), if the workflow needs
   one.
5. Render PDFs with [jobbot/render.py](./jobbot/render.py).
6. Save sidecar JSON when the workflow supports it.
7. Record the URL and status with [jobbot/tracker.py](./jobbot/tracker.py).

Generated PDFs are written under `output/` unless project configuration redirects rendering.

## 📊 Tracker and generated links

[jobbot/tracker.py](./jobbot/tracker.py) is the central history writer:

- Raw history is stored in `data/jobs.db`.
- The Excel tracker is `data/applications.xlsm`.
- The URL column receives the discovered or supplied job URL.
- Resume and cover-letter paths can become workbook hyperlinks.
- LinkedIn URLs are opened using `microsoft-edge:` hyperlinks on Windows.
- Existing rows are matched and updated instead of blindly duplicated.

Typical tracked status values include:

- `dry_run`
- `apply_manually`
- `applied`
- `draft_saved`
- `draft_local`
- `low_fit`
- `low_match`
- `excluded`
- `error`

The React Applications page in
[frontend-react-web-pages/src/pages/ApplicationsPage.jsx](./frontend-react-web-pages/src/pages/ApplicationsPage.jsx)
does not maintain a separate database. It reads through Spring's
[backend-spring/src/main/java/com/jobbot/dashboard/controller/WorkbookProxyController.java](./backend-spring/src/main/java/com/jobbot/dashboard/controller/WorkbookProxyController.java),
which proxies `/api/dashboard`, `/api/applications`, `/api/resume`, and status updates to
[jobbot/web.py](./jobbot/web.py).

The Python workbook API reads and updates `data/applications.xlsm` through
[jobbot/dashboard_data.py](./jobbot/dashboard_data.py).

## 🧪 Limit and dry-run behavior

`--limit 2` means process at most two eligible/new jobs in that run. It does not mean “open exactly
two links regardless of filters.” Filtering, provider errors, duplicate detection, and missing
descriptions can reduce the final number.

Google direct/SerpApi providers may be asked for more than the final limit so they can skip
duplicates or invalid results. LinkedIn similarly discovers a larger candidate pool before selecting
jobs for preparation and application.

Dry-run behavior:

| Workflow | What dry-run does |
|---|---|
| Google Jobs | Searches and lists jobs; does not create tailored resumes unless dry-run is disabled |
| LinkedIn | Searches, prepares resumes, opens application scopes, and fills forms without clicking Submit |
| URL/build/tailor/prepare | This is a manual preparation workflow, not a submitted application |

## 🧭 Start-to-link example

For this command:

```powershell
.\jb apply google --limit 2
```

The call sequence is:

1. [jb.cmd](./jb.cmd) launches [jobbot.py](./jobbot.py) with the virtual environment.
2. `argparse` in [jobbot.py](./jobbot.py) creates `platform="google"` and `limit=2`.
3. `cmd_apply()` loads profile/search settings.
4. [jobbot/platforms/google_jobs.py](./jobbot/platforms/google_jobs.py) calls
   [jobbot/platforms/public_search.py](./jobbot/platforms/public_search.py).
5. Direct or SerpApi search returns external employer URLs.
6. [jobbot/jobpage.py](./jobbot/jobpage.py) attempts to read the description.
7. [jobbot/tailor.py](./jobbot/tailor.py) and [jobbot/render.py](./jobbot/render.py) create documents.
8. [jobbot/tracker.py](./jobbot/tracker.py) stores the URL and creates the Excel hyperlink.
9. The React Applications page reads the same workbook through Spring and the Python API.

If the command is started from Bot Studio instead of the terminal, the chain begins in
[frontend-react-web-pages/src/pages/JobBotPage.jsx](./frontend-react-web-pages/src/pages/JobBotPage.jsx)
and passes through
[backend-spring/src/main/java/com/jobbot/dashboard/tasks/JobCommandBuilder.java](./backend-spring/src/main/java/com/jobbot/dashboard/tasks/JobCommandBuilder.java)
before reaching [jobbot.py](./jobbot.py).

## 🧪 End-to-end operating runbook

### ✅ First-time setup

1. Start from the repository root.
2. Run `Launch JobBot.bat` on Windows or `setup.sh` on macOS/Linux.
3. Add the AI credential or authenticate the AI CLI.
4. Add `SERPAPI_API_KEY` only if using SerpApi Google Jobs.
5. Import the LinkedIn profile PDF.
6. Review profile and search YAML files.
7. Review answer and visa files.
8. Start the local dashboard.

### 🔎 Discovery

```powershell
.\jb apply google --dry-run -n 3
.\jb apply linkedin -n 3
```

For a one-off employer posting:

```powershell
.\jb prepare --url "https://company.example/careers/role"
```

### ✍️ Preparation

- Review generated resume and cover-letter PDFs under `output/`.
- Review the ATS report.
- Confirm title, company, URL, fit, and location.
- Correct profile facts if generated documents contain errors.

### 🌐 Application

- Google: apply manually on the external employer URL.
- LinkedIn default: run dry-run and review the forms.
- LinkedIn live: enable `--live` only after review and use a low limit first.
- Generic URL: review and submit the prefilled form manually.

### 📊 Tracking

```powershell
.\jb stats
.\jb history -n 50
.\jb history --refresh
```

Keep Excel closed during status updates. Review [safety and troubleshooting](./docs/safety-and-troubleshooting.md)
for lock, login, provider, and workbook recovery steps.
