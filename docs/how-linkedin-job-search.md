# 💼 LinkedIn Job Search

This page describes every LinkedIn discovery and application path.

## 🚪 Entry points

### ⌨️ Terminal

```powershell
.\jb apply linkedin --dry-run -n 5
.\jb apply linkedin --live -n 5
.\jb manual linkedin -n 10
```

The command parser is in [../jobbot.py](../jobbot.py). `cmd_apply()` dispatches to
[../jobbot/platforms/linkedin.py](../jobbot/platforms/linkedin.py). `cmd_manual()` dispatches to
the `prepare_manual()` function in the same module.

### 🖥️ Bot Studio

The frontend is [../frontend-react-web-pages/src/pages/JobBotPage.jsx](../frontend-react-web-pages/src/pages/JobBotPage.jsx).
The actions are:

- `LINKEDIN_SEARCH`
- `LINKEDIN_APPLY`
- `LINKEDIN_LOGIN`

The request becomes a CLI command in
[../backend-spring/src/main/java/com/jobbot/dashboard/tasks/JobCommandBuilder.java](../backend-spring/src/main/java/com/jobbot/dashboard/tasks/JobCommandBuilder.java).
Examples:

```text
apply linkedin --keywords "Python" "Backend" --location India --limit 5 --dry-run
apply linkedin --limit 5 --live
login linkedin
```

## 🔎 Job discovery

The public guest-search implementation is
[../jobbot/platforms/linkedin_public.py](../jobbot/platforms/linkedin_public.py).

It:

1. Reads keywords, location, posted-time, and remote preferences from `settings/job-search.yaml`.
2. Calls LinkedIn's guest search endpoint.
3. Splits the HTML into job-card fragments.
4. Reads the numeric job ID.
5. Creates `https://www.linkedin.com/jobs/view/<job-id>/`.
6. Reads title, company, and location from the card.
7. Fetches public job details for the description and Easy Apply marker.

The URL is the canonical public job page, not a temporary Google redirect.

### 🕒 Posted-time conversion

`posted_seconds()` in [../jobbot/platforms/linkedin_public.py](../jobbot/platforms/linkedin_public.py)
converts values such as `30m`, `1h`, `6h`, `24h`, `3d`, and `1w` to the `f_TPR=r<seconds>` LinkedIn
query parameter.

### ✅ Easy Apply detection

LinkedIn public detail HTML is searched for `public_jobs_apply-link-*`. The result is normalized to:

- `True`: an Easy Apply button is likely available.
- `False`: an offsite/company-site application is indicated.
- `None`: Easy Apply status could not be determined.

## ✍️ Preparation

The main LinkedIn orchestration is [../jobbot/platforms/linkedin.py](../jobbot/platforms/linkedin.py).

It:

1. Ensures the isolated browser has a login.
2. Reads profile, keywords, location, and application limits.
3. Discovers more candidates than the requested limit.
4. Prepares several resumes concurrently.
5. Applies country, skill-overlap, fit, and ATS thresholds.
6. Opens each job and chooses the application path.

Profile loading comes from [../jobbot/profile.py](../jobbot/profile.py). Resume tailoring comes from
[../jobbot/tailor.py](../jobbot/tailor.py), ATS checks come from
[../jobbot/ats.py](../jobbot/ats.py), and PDF rendering comes from
[../jobbot/render.py](../jobbot/render.py).

## 🌐 Browser session

[../jobbot/browser.py](../jobbot/browser.py) creates the Playwright browser session. It may use the
saved Chrome profile or fall back to Chromium.

[../jobbot/platforms/linkedin.py](../jobbot/platforms/linkedin.py) calls `ensure_login(page)` before
search/application work. A missing login causes the workflow to stop and directs the user to
`jb login linkedin`.

Bot Studio has a dedicated `LINKEDIN_LOGIN` action:

1. Spring launches `python jobbot.py login linkedin`.
2. The browser login page stays open.
3. The user signs in in the browser.
4. The user clicks **Finish sign-in** in Bot Studio.
5. Spring sends Enter to the waiting process through `completeLogin()`.

## 🧪 Dry-run and live modes

The terminal default for LinkedIn is dry-run:

```powershell
.\jb apply linkedin -n 5
```

To submit, the user must explicitly request live mode:

```powershell
.\jb apply linkedin --live -n 5
```

In dry-run:

- Job discovery still runs.
- A tailored resume may be generated.
- The Easy Apply scope is found.
- Forms are filled according to the implementation.
- Submit is not clicked.

In live mode:

- Submission must be explicitly enabled.
- The application has anti-spam delays between accepted submissions.
- A form that cannot be completed is not silently submitted.

Bot Studio additionally requires both:

- `dryRun=false`
- `confirmSubmission=true`

Spring rejects live LinkedIn actions if the confirmation checkbox is not set.

## 📋 Application result states

`apply_job()` in [../jobbot/platforms/linkedin.py](../jobbot/platforms/linkedin.py) normalizes common
outcomes:

| State              | Meaning                                                              |
| ------------------ | -------------------------------------------------------------------- |
| `applied`        | The flow reports a submitted application                             |
| `dry_run`        | The form scope was reached without Submit                            |
| `apply_manually` | Easy Apply is unavailable or a manual limit/offsite path is required |
| `draft_saved`    | The form saved a draft but was not submitted                         |
| `draft_local`    | A local draft state was used for incomplete form data                |
| `error`          | A browser/form error occurred                                        |
| `low_fit`        | Job fit was below threshold                                          |
| `low_match`      | ATS match was below threshold                                        |

The state and job URL are passed to `tracker.record()` in
[../jobbot/tracker.py](../jobbot/tracker.py).

## 🏢 Offsite/manual workflow

LinkedIn jobs that do not expose Easy Apply can be prepared manually:

```powershell
.\jb manual linkedin -n 10
```

This runs `prepare_manual()` in [../jobbot/platforms/linkedin.py](../jobbot/platforms/linkedin.py).
It searches for offsite jobs, tailors a resume, and records `apply_manually` rather than trying to
submit the application.

The same state is used when an Easy Apply limit or offsite/company-page flow is detected.

## 📊 Tracking and links

The record contains:

- Platform: `linkedin`
- Numeric LinkedIn job ID
- Title
- Company
- Public job URL
- Status
- ATS score
- Fit score
- Resume PDF path
- Note

`tracker.record()` writes both SQLite and Excel. Excel stores the URL as a clickable link.
LinkedIn URLs are given a Microsoft Edge hyperlink target in
[../jobbot/tracker.py](../jobbot/tracker.py).

The local database is `data/jobs.db`. The workbook is `data/applications.xlsm`.

## 🛡️ Safety and limits

- User answers and browser state are local.
- LinkedIn credentials remain in the browser profile.
- Live submission is opt-in.
- Bot Studio requires an extra live-submission confirmation.
- Existing tracked jobs are skipped by `tracker.seen()`.
- The limit is a completed-job target, not always an exact prepared/resume count.
