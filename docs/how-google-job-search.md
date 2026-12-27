# 🔎 Google Job Search

This page explains direct Google search and SerpApi Google Jobs discovery.

## 🚪 Entry points

Terminal:

```powershell
.\jb apply google --dry-run -n 3
.\jb apply google -n 5
.\jb apply google "Java Developer,Backend Engineer" -n 5
.\jb apply google --keywords "Java Developer" "Backend Engineer" --location India --limit 5
```

Browser:

- Route: `/jobbot`
- Frontend: [../frontend-react-web-pages/src/pages/JobBotPage.jsx](../frontend-react-web-pages/src/pages/JobBotPage.jsx)
- Action: `GOOGLE_JOBS`

Google Jobs is manual-only. The workflow never clicks an employer's Submit button.

## 🔑 Search keywords

In [../jobbot/platforms/google_jobs.py](../jobbot/platforms/google_jobs.py),
`profile_search_keywords()` creates terms from:

1. `profile.headline`
2. The first two profile experience titles
3. Configured `search.keywords`

Duplicates are removed case-insensitively.

An explicit `--keywords` or positional search term overrides the saved profile terms. A job URL
entered in the Google keyword field is rejected. Use the URL/build workflow instead.

Location resolution uses:

- Explicit `--location`
- `search.location`
- Profile/contact location
- Country search expansion, including configured remote search

The location expansion logic is in [../jobbot/config.py](../jobbot/config.py).

## ☁️ Provider selection

The provider is `search.google_jobs_provider` in `settings/job-search.yaml`.

Supported values:

- `direct`
- `serpapi`

The orchestrator is [../jobbot/platforms/google_jobs.py](../jobbot/platforms/google_jobs.py).
The provider implementations are in [../jobbot/platforms/public_search.py](../jobbot/platforms/public_search.py).

### 🌐 Direct provider

For each keyword and location, `google_search()` builds:

```text
https://www.google.com/search?q=<keyword>+jobs+<location>&udm=8&hl=en&num=10
```

It is implemented in [../jobbot/platforms/public_search.py](../jobbot/platforms/public_search.py).

The process is:

1. Send an ordinary HTTP GET.
2. Detect Google automated-traffic challenge pages.
3. Parse cards with `_GoogleJobsParser`.
4. Render the search page with Playwright if HTML cards are missing.
5. Parse title, company, location, card ID, and card links.
6. Convert a link to an external employer URL.
7. Skip duplicates and already-tracked IDs.
8. Yield only up to the provider's requested amount.

Google can challenge public requests. The bot does not retry or bypass the challenge.

### ☁️ SerpApi provider

`google_jobs_api_search()` constructs a SerpApi request:

```text
https://serpapi.com/search.json?<encoded google_jobs parameters>
```

It sends:

- `engine=google_jobs`
- `q=<keyword> jobs`
- `location=<location>`
- `hl=en`
- `api_key=<SERPAPI_API_KEY>`

It reads the `jobs_results` array and, for every result:

1. Reads `apply_options`.
2. Finds an option with an external employer link.
3. Uses `job_id` or the external URL as the internal job ID.
4. Reads title, company, location, description, schedule type, and provider description.
5. Skips already tracked results.

The key is read from the ignored root `.env` file and is not written to YAML.

## 🎯 Search queries follow configured rules

Google and SerpApi searches now add dynamic modifiers from `settings/job-search.yaml`:

- Required `required_skills_any` terms are expressed as an OR clause.
- Fresher mode adds fresher/entry-level terms.
- `max_required_experience_years` adds negative terms for higher year ranges.
- `exclude_title_words` and `fresher_exclude_title_words` are converted to negative title terms.
- `exclude_skills` is converted to negative skill terms.
- Search location is added to the direct provider query or passed to the provider as a location.

No role, skill, title, or experience values are hardcoded in the Google provider. The query is rebuilt
from the active settings each run.

## 🕒 Posted-time filters

Direct Google supports:

| User value | Google query |
|---|---|
| `1h` | `tbs=qdr:h` |
| `24h` | `tbs=qdr:d` |
| `1w` | `tbs=qdr:w` |

SerpApi does not expose a documented posted-time parameter in this project. Passing `-t/--posted`
with SerpApi stops the workflow and shows an explanatory message.

Bot Studio validates Google posted values against `1h`, `24h`, and `1w`.

## 🔗 External URL extraction

Both providers use `_google_external_url()` in
[../jobbot/platforms/public_search.py](../jobbot/platforms/public_search.py).

The function:

1. HTML-unescapes the href.
2. Resolves relative URLs against `https://www.google.com`.
3. Treats Google `/url` and `/aclk` redirects specially.
4. Reads `q`, `url`, or `adurl` from redirect parameters.
5. Recursively unwraps the target.
6. Rejects hosts belonging to Google.
7. Rejects non-HTTP(S) schemes.
8. Removes fragments.

The resulting value is an external URL such as:

```text
https://careers.example.com/jobs/python-engineer
```

That URL is:

- Printed in the terminal.
- Stored in `data/jobs.db`.
- Written to `data/applications.xlsm`.
- Displayed through the React Applications page.

## 🔢 Limit behavior

`--limit 2` means [../jobbot/platforms/google_jobs.py](../jobbot/platforms/google_jobs.py) stops
after two matching jobs from the provider iteration.

The provider is asked for five times the limit by default, with a minimum of the limit, to allow:

- Duplicate removal
- Already-tracked job removal
- Invalid or missing links
- Qualification failures

The `found` counter stops at the limit after provider results reach it.

## 🧪 Dry-run

With `--dry-run`:

- Search is still executed.
- The Google/provider request still occurs.
- SerpApi usage may still be charged.
- The title, company, location, and URL are printed.
- The result is recorded as `dry_run`.
- No resume or cover letter is generated.

This mode is useful for discovery and link collection.

## ✍️ Normal Google run

Without `--dry-run`, [../jobbot/platforms/google_jobs.py](../jobbot/platforms/google_jobs.py):

1. Prints the discovered title and employer URL.
2. Calls [../jobbot/jobpage.py](../jobbot/jobpage.py) to fetch the description.
3. Uses provider description text if page extraction fails but the description is long enough.
4. Replaces title/company/URL with extracted details when available.
5. Runs excluded-company and search-criteria gates.
6. Checks skill overlap.
7. Runs the fit check.
8. Tailors a resume.
9. Checks the ATS threshold.
10. Writes a cover letter.
11. Renders resume and cover-letter PDFs.
12. Records `apply_manually`.

The PDFs and cover letters are written under `output/`. A sidecar JSON file contains the normalized
job, resume, report, cover letter, and cover-letter PDF path.

## 📄 Direct page-description extraction

[../jobbot/jobpage.py](../jobbot/jobpage.py) tries in this order:

1. LinkedIn-specific public extraction for `/jobs/view/<id>`.
2. JSON-LD `JobPosting` objects.
3. Open Graph title/site/description metadata.
4. HTML title and body text.

It rejects descriptions shorter than 80 characters.

## 🖥️ Browser routing

Bot Studio sends `GOOGLE_JOBS` to Spring:

```text
JobBotPage.jsx
  -> api.ts
  -> POST /api/tasks
  -> JobTaskController.java
  -> JobTaskService.java
  -> JobCommandBuilder.java
  -> python .\jobbot.py apply google ...
```

Relevant files:

- [../frontend-react-web-pages/src/pages/JobBotPage.jsx](../frontend-react-web-pages/src/pages/JobBotPage.jsx)
- [../frontend-react-web-pages/src/api.ts](../frontend-react-web-pages/src/api.ts)
- [../backend-spring/src/main/java/com/jobbot/dashboard/controller/JobTaskController.java](../backend-spring/src/main/java/com/jobbot/dashboard/controller/JobTaskController.java)
- [../backend-spring/src/main/java/com/jobbot/dashboard/service/JobTaskService.java](../backend-spring/src/main/java/com/jobbot/dashboard/service/JobTaskService.java)
- [../backend-spring/src/main/java/com/jobbot/dashboard/tasks/JobCommandBuilder.java](../backend-spring/src/main/java/com/jobbot/dashboard/tasks/JobCommandBuilder.java)

## 📊 Tracking

[../jobbot/tracker.py](../jobbot/tracker.py) records:

- `platform=google`
- Provider-derived or employer job ID
- Employer title and company
- External employer URL
- Status
- ATS and fit scores
- Resume path
- Manual-application note

The tracker writes to SQLite and Excel. Excel sets a hyperlink on the URL cell.

## 📄 Discovery versus resume preparation

Discovery and resume preparation are separate stages:

1. Google or SerpApi finds an external employer link.
2. Jobbot records the URL and title.
3. The search-criteria, skill, location, experience, fit, and ATS gates decide whether to create PDFs.
4. Rejected listings remain tracker rows with `N/A` in the Resume PDF column.

LinkedIn and Google share `tailor.search_criteria_gate()`. LinkedIn only has the listings that pass
the current fresher/skill rules; Google also fetches listings, but many can be rejected by the same rules.

For discovery-only runs, use `--dry-run`. It keeps discovered links and skips resume generation.
For normal runs, review the Excel `Note` column before changing
[job-search.yaml](../settings/job-search.yaml) or
[application-settings.yaml](../settings/application-settings.yaml).
