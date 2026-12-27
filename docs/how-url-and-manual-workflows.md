# 🔗 URL and Manual Workflows

This page covers all workflows that begin with an employer or public job URL.

## 🚪 Available commands

```powershell
.\jb build --url "https://company.example/careers/python-engineer"
.\jb tailor --url "https://company.example/careers/python-engineer"
.\jb prepare --url "https://company.example/careers/python-engineer"
.\jb apply url "https://company.example/careers/python-engineer"
.\jb manual linkedin -n 10
```

The parser and dispatch are in [../jobbot.py](../jobbot.py).

## 🏗️ `build --url`

`cmd_build()` in [../jobbot.py](../jobbot.py) handles `build --url`.

It calls [../jobbot/jobpage.py](../jobbot/jobpage.py) to extract:

- Final URL
- Title
- Company
- Job description
- Optional company job ID
- Location
- Employment type

It then:

1. Loads profile data.
2. Calls [../jobbot/tailor.py](../jobbot/tailor.py).
3. Renders a resume PDF with [../jobbot/render.py](../jobbot/render.py).
4. Writes job/resume JSON alongside the PDF.
5. Records `apply_manually` in [../jobbot/tracker.py](../jobbot/tracker.py).

Without `--url`, `build --role` creates a general/master resume instead.

## ✍️ `tailor --url`

`cmd_tailor()` in [../jobbot.py](../jobbot.py) opens the URL in Playwright:

1. Navigates to the URL.
2. Waits three seconds.
3. Reads `page.inner_text("body")`.
4. Uses the page title or supplied title.
5. Uses `tailored_resume()` from [../jobbot/pipeline.py](../jobbot/pipeline.py).
6. Renders the resume.
7. Tracks the URL as `apply_manually`.

This is a browser text workflow, while `prepare --url` also uses structured page extraction and a
cover letter.

## 📄 `prepare --url`

`cmd_prepare()` in [../jobbot.py](../jobbot.py) is the most complete single-URL workflow.

It accepts:

- `--url`: required
- `--jd`: optional description file
- `--title`: optional title override
- `--company`: optional company override

If the JD, title, or company is missing, it calls `jobpage.extract(url)`.

It then:

1. Loads the profile.
2. Runs [../jobbot/tailor.py](../jobbot/tailor.py).
3. Runs [../jobbot/coverletter.py](../jobbot/coverletter.py).
4. Renders the resume and cover letter with [../jobbot/render.py](../jobbot/render.py).
5. Writes sidecar JSON.
6. Records `apply_manually`.

The JSON contains the job URL, JD source, resume, ATS report, cover letter, and cover-PDF path.

## 🌐 `apply url`

`apply url <URL>` does not submit automatically.

[../jobbot/platforms/generic.py](../jobbot/platforms/generic.py) opens the URL in the browser
session and fills supported form fields. [../jobbot/formfill.py](../jobbot/formfill.py) contains
the browser-side form field mapping and filling logic.

The workflow deliberately stops at review. The user reviews the form and clicks Submit manually.

`cmd_apply()` in [../jobbot.py](../jobbot.py) rejects `--live` for URL mode.

## 💼 `manual linkedin`

`manual linkedin -n 10` searches LinkedIn for offsite applications and prepares resumes.

The parser is in [../jobbot.py](../jobbot.py). `prepare_manual()` is in
[../jobbot/platforms/linkedin.py](../jobbot/platforms/linkedin.py).

It:

1. Loads LinkedIn public search results.
2. Requests offsite/job-page candidates.
3. Applies fit and description checks.
4. Generates a resume for each eligible job.
5. Records `apply_manually`.
6. Never submits a LinkedIn or employer form.

## 📄 Public page extraction

[../jobbot/jobpage.py](../jobbot/jobpage.py) is the common page reader.

The extraction chain is:

1. Detect LinkedIn `/jobs/view/<numeric-id>/`.
2. Parse LinkedIn public details.
3. Fetch the final URL and HTML.
4. Parse JSON-LD `JobPosting` objects.
5. Read Open Graph metadata.
6. Read HTML `<title>`, description metadata, and body text.
7. Reject pages with no title or job description shorter than 80 characters.

For LinkedIn URLs, the numeric ID is sent to
[../jobbot/platforms/linkedin_public.py](../jobbot/platforms/linkedin_public.py).

For JSON-LD, the module reads:

- `title`
- `hiringOrganization.name`
- `description`
- `identifier.value`
- `jobLocation`
- `employmentType`

## 🧩 Title, company, and URL fallback

If extraction does not provide a field:

- Title can fall back to the resume headline or supplied title.
- Company can fall back to the URL hostname.
- URL can become the final redirected URL.
- Job description can come from `--jd`.
- Missing title or insufficient description produces an explicit error.

The generic page reader is in [../jobbot/jobpage.py](../jobbot/jobpage.py). The URL-or-JD combination
is assembled in `cmd_prepare()` in [../jobbot.py](../jobbot.py).

## 📊 Tracker and generated links

All manual URL workflows call [../jobbot/tracker.py](../jobbot/tracker.py).

A record normally includes:

- Platform: `manual`
- Job ID: URL or company job ID
- Title
- Company
- Job URL
- `apply_manually` status
- ATS score
- Resume PDF path
- Cover-letter or source note

SQLite stores `data/jobs.db`. Excel stores `data/applications.xlsm`.
The URL is written to the workbook and made clickable.
