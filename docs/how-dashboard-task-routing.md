# 🖥️ Dashboard and Task Routing

This document follows a Bot Studio task from the React page through Spring Boot to Python and back.

## 🚪 Frontend entry

The route is `/jobbot`, declared in [../frontend-react-web-pages/src/App.tsx](../frontend-react-web-pages/src/App.tsx).

The control page is [../frontend-react-web-pages/src/pages/JobBotPage.jsx](../frontend-react-web-pages/src/pages/JobBotPage.jsx).

The page has five actions:

| Frontend action | Generated Python command |
|---|---|
| `LINKEDIN_SEARCH` | `apply linkedin` |
| `LINKEDIN_APPLY` | `apply linkedin --live` only after confirmation |
| `GOOGLE_JOBS` | `apply google` |
| `BUILD_RESUME` | `build --url ...` or `build --role ...` |
| `LINKEDIN_LOGIN` | `login linkedin` |

The frontend API is [../frontend-react-web-pages/src/api.ts](../frontend-react-web-pages/src/api.ts).

It sends:

- `POST /api/tasks` to start a workflow.
- `GET /api/tasks` to poll the task list.
- `POST /api/tasks/<id>/complete-login` to finish LinkedIn sign-in.
- `POST /api/tasks/<id>/cancel` to stop a task.

It uses [../frontend-react-web-pages/src/types.ts](../frontend-react-web-pages/src/types.ts) for task
and dashboard shapes.

## ☕ Spring task controller

The controller is
[../backend-spring/src/main/java/com/jobbot/dashboard/controller/JobTaskController.java](../backend-spring/src/main/java/com/jobbot/dashboard/controller/JobTaskController.java).

The request is
[../backend-spring/src/main/java/com/jobbot/dashboard/dto/JobTaskRequest.java](../backend-spring/src/main/java/com/jobbot/dashboard/dto/JobTaskRequest.java).

The controller delegates to
[../backend-spring/src/main/java/com/jobbot/dashboard/service/JobTaskService.java](../backend-spring/src/main/java/com/jobbot/dashboard/service/JobTaskService.java).

Spring validates URL length, keyword length, location length, minimum limit, and posted-time syntax
before Java command construction.

## 🛠️ Command construction

[../backend-spring/src/main/java/com/jobbot/dashboard/tasks/JobCommandBuilder.java](../backend-spring/src/main/java/com/jobbot/dashboard/tasks/JobCommandBuilder.java)
does the action-specific conversion.

It:

1. Resolves the Python executable.
2. Resolves `jobbot.py` from the repository root.
3. Builds an argument list.
4. Splits comma-separated frontend keywords.
5. Revalidates URLs.
6. Adds `--dry-run` or `--live`.
7. Creates a display command for the terminal panel.

For example:

```text
Frontend Google request
  action=GOOGLE_JOBS
  keywords=Python Engineer
  location=India
  limit=2
  dryRun=true

Spring command
  <python executable> jobbot.py apply google
  --keywords "Python Engineer"
  --location India
  --limit 2
  --dry-run
```

The Java resolver is
[../backend-spring/src/main/java/com/jobbot/dashboard/python/PythonExecutable.java](../backend-spring/src/main/java/com/jobbot/dashboard/python/PythonExecutable.java).

## ⚙️ Task process runner

[../backend-spring/src/main/java/com/jobbot/dashboard/service/JobTaskService.java](../backend-spring/src/main/java/com/jobbot/dashboard/service/JobTaskService.java)
uses `ProcessBuilder`:

- Working directory: repository root
- Environment: `PYTHONUTF8=1`
- Environment: `PYTHONUNBUFFERED=1`
- stdout and stderr: combined
- Concurrent tasks: only one active task
- History: last 20 tasks
- Log limit: 500 lines per task

The frontend polls every 1.2 seconds and displays stdout in a live task terminal.

The task runner can:

- Stop a process tree.
- Mark cancellation.
- Mark success or failure from the exit code.
- Capture the LinkedIn login process for `Finish sign-in`.

## 🐍 Python CLI dispatch

The process executes [../jobbot.py](../jobbot.py).

The `argparse` parser maps its subcommands and options to `cmd_*` functions:

- `apply` -> `cmd_apply`
- `build` -> `cmd_build`
- `tailor` -> `cmd_tailor`
- `prepare` -> `cmd_prepare`
- `manual` -> `cmd_manual`
- `login` -> `cmd_login`

The CLI then loads settings and profile data and dispatches to the selected platform module.

## 🧩 Python workflow modules

| Workflow | Primary Python file |
|---|---|
| Shared apply orchestration | [../jobbot.py](../jobbot.py) |
| Profile loading | [../jobbot/profile.py](../jobbot/profile.py) |
| Google discovery | [../jobbot/platforms/google_jobs.py](../jobbot/platforms/google_jobs.py) |
| Direct/SerpApi search | [../jobbot/platforms/public_search.py](../jobbot/platforms/public_search.py) |
| LinkedIn public search | [../jobbot/platforms/linkedin_public.py](../jobbot/platforms/linkedin_public.py) |
| LinkedIn browser apply | [../jobbot/platforms/linkedin.py](../jobbot/platforms/linkedin.py) |
| Generic URL apply | [../jobbot/platforms/generic.py](../jobbot/platforms/generic.py) |
| Public job-page extraction | [../jobbot/jobpage.py](../jobbot/jobpage.py) |
| Resume tailoring | [../jobbot/tailor.py](../jobbot/tailor.py) |
| ATS matching | [../jobbot/ats.py](../jobbot/ats.py) |
| Cover letters | [../jobbot/coverletter.py](../jobbot/coverletter.py) |
| PDF rendering | [../jobbot/render.py](../jobbot/render.py) |
| SQLite/Excel tracking | [../jobbot/tracker.py](../jobbot/tracker.py) |

## 📊 Workbook API

The Applications and Overview pages use separate reads and updates from task execution.

Spring's
[../backend-spring/src/main/java/com/jobbot/dashboard/controller/WorkbookProxyController.java](../backend-spring/src/main/java/com/jobbot/dashboard/controller/WorkbookProxyController.java)
proxies workbook requests to Python:

- `/api/dashboard`
- `/api/applications`
- `/api/applications/status`
- `/api/resume`
- `/api/health`

The Python HTTP server is [../jobbot/web.py](../jobbot/web.py).

The workbook implementation is [../jobbot/dashboard_data.py](../jobbot/dashboard_data.py).

Spring may start the Python API automatically through
[../backend-spring/src/main/java/com/jobbot/dashboard/python/PythonApiProcess.java](../backend-spring/src/main/java/com/jobbot/dashboard/python/PythonApiProcess.java).

The API uses `data/applications.xlsm` and is restricted to local browser requests.

## 📋 Applications frontend

[../frontend-react-web-pages/src/pages/ApplicationsPage.jsx](../frontend-react-web-pages/src/pages/ApplicationsPage.jsx)
calls `getApplications()` and `updateStatus()` in
[../frontend-react-web-pages/src/api.ts](../frontend-react-web-pages/src/api.ts).

It provides:

- Search
- Status filter
- Sorting
- Pagination
- Column resizing
- Job URL links
- Resume PDF links
- Status editing

It never opens or edits `applications.xlsm` directly in JavaScript.

## 🧭 Separate Bot Studio pages

The former single Bot Studio screen is split into three routes:

- `/jobbot` — workflow launcher and configuration form
- `/jobbot/terminal` — live/latest terminal output
- `/jobbot/terminal/<task-id>` — one specific task terminal
- `/jobbot/history` — searchable, filterable persisted run history

Starting a workflow automatically opens its dedicated terminal page. Each history row opens the
selected task terminal. Terminal output and task status use the existing Spring `/api/tasks` API.

## 🗂️ Persistent run history

Every task started from Bot Studio creates a timestamped directory under
`output/run-history/`:

```text
output/run-history/<timestamp>-<task-id>/
  details.json
  terminal.log
  tracker.json
```

The files contain:

- `details.json`: task action, displayed command, status, timestamps, exit code, and complete task logs.
- `terminal.log`: the same terminal output shown by Bot Studio.
- `tracker.json`: a workbook snapshot of tracker rows captured when the task finishes.

History is loaded when Spring starts, so completed runs remain available after dashboard restart.
The task list is no longer limited to a fixed in-memory-only number of recent runs.

## ♻️ Workbook cache and refresh

The Applications page loads one complete workbook snapshot with up to 10,000 rows and stores it in
browser session cache. Navigation among Home, Overview, Bot Studio, and Applications does not
automatically re-read the workbook.

Use **Refresh** on Applications or Overview to read `applications.xlsm` again. Status edits
automatically invalidate the Applications cache after a save or conflict, so the next refresh loads
current workbook state.

## 📄 Google rows without resumes

A Google result rejected by the search, fresher, experience, skill, visa, fit, or ATS rules remains
a tracker row with `Resume PDF = N/A`.

The Applications page now keeps these rows visible. Use Status, Note, Job Title, Company, and URL
to inspect the rejection reason and open the employer page manually.
