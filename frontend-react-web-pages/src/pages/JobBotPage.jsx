import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getTasks, startTask } from "../api";
import { PageHeading } from "../components/PageHeading";

const ACTIONS = [
  {
    id: "LINKEDIN_SEARCH",
    label: "Scrape Jobs from LinkedIn",
    description: "Search LinkedIn jobs with an optional dry run or live submissions.",
  },
  {
    id: "LINKEDIN_APPLY",
    label: "LinkedIn apply",
    description: "Run LinkedIn application work; live submission requires extra confirmation.",
  },
  {
    id: "GOOGLE_JOBS",
    label: "Scrape jobs from Google",
    description: "Discover jobs or prepare documents for manual applications.",
  },
  {
    id: "BUILD_RESUME",
    label: "Build resume + cover letter from a job URL",
    description: "Read a job posting and tailor a resume and cover letter to that role.",
  },
  {
    id: "PREPARE_CSV_BATCH",
    label: "Prepare resume + cover letter from CSV file (batch)",
    description: "Read data/Jobs.csv one row at a time and prepare documents for every valid job link.",
  },
  {
    id: "LINKEDIN_LOGIN",
    label: "Sign in to LinkedIn",
    description: "Open the bot browser session and confirm sign-in here.",
  },
];

const EMPTY_REQUEST = {
  action: "LINKEDIN_SEARCH",
  keywords: "",
  url: "",
  title: "",
  company: "",
  description: "",
  location: "",
  limit: null,
  posted: "",
  dryRun: true,
  confirmSubmission: false,
};

const POSTED_OPTIONS = [
  ["30m", "30 minutes"],
  ["1h", "1 hour"],
  ["6h", "6 hours"],
  ["24h", "24 hours"],
  ["3d", "3 days"],
  ["1w", "1 week"],
];

function isJobUrl(value) {
  return /^https?:\/\//i.test(value.trim());
}

function isActive(task) {
  return ["QUEUED", "STARTING", "RUNNING", "CANCELLING"].includes(task.status);
}

export function JobBotPage() {
  const navigate = useNavigate();
  const [form, setForm] = useState(EMPTY_REQUEST);
  const [activeTask, setActiveTask] = useState(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const tasks = await getTasks();
        if (active) setActiveTask(tasks.find(isActive) ?? null);
      } catch {
        // The launcher remains usable if task status cannot be read.
      }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 1200);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const selectedAction = ACTIONS.find((action) => action.id === form.action);
  const googleKeywordIsUrl = form.action === "GOOGLE_JOBS" && isJobUrl(form.keywords);

  const updateForm = (key, value) => {
    setForm((current) => ({ ...current, [key]: value }));
  };

  const submit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const task = await startTask(form);
      navigate(`/jobbot/terminal/${task.id}`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not start this JobBot task.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="jobbot-page">
      <PageHeading
        actions={
          null
        }
        description="Choose a workflow and launch a controlled local task."
        eyebrow="JOBBOT CONTROL ROOM"
        title="Start a workflow"
      />

      {activeTask ? (
        <div className="jobbot-active-banner">
          <div>
            <span aria-hidden="true">⏳</span>
            <div>
              <strong>A JobBot task is already running</strong>
              <small>{activeTask.command}</small>
            </div>
          </div>
          <Link className="button button-primary" to={`/jobbot/terminal/${activeTask.id}`}>
            Open terminal
          </Link>
        </div>
      ) : null}

      <section className="interactive-card jobbot-launch-card">
        <div className="jobbot-section-title">
          <span className="jobbot-section-icon" aria-hidden="true">✨</span>
          <div>
            <h2>Configure a task</h2>
            <p>{selectedAction?.description}</p>
          </div>
        </div>
        <div className="jobbot-settings-note" role="note">
          <span aria-hidden="true">⚙️</span>
          <span>Leave fields blank to use saved settings. Entered values override one run only.</span>
        </div>

        <form className="jobbot-form" onSubmit={submit}>
          <label>
            Workflow
            <select
              onChange={(event) => {
                const action = event.target.value;
                setForm((current) => ({
                  ...current,
                  action,
                  dryRun: true,
                  url: "",
                  posted: action === "GOOGLE_JOBS" ? "" : current.posted,
                  confirmSubmission: false,
                }));
              }}
              value={form.action}
            >
              {ACTIONS.map((action) => (
                <option key={action.id} value={action.id}>{action.label}</option>
              ))}
            </select>
          </label>

          {form.action === "BUILD_RESUME" ? (
            <>
              <label>
                <span>Job posting URL <span className="optional-label">Optional</span></span>
                <input
                  maxLength={2048}
                  onChange={(event) => updateForm("url", event.target.value)}
                  placeholder="https://company.com/careers/software-engineer"
                  type="url"
                  value={form.url}
                />
                <small>JobBot reads the posting, and the manual fields below override missing page details.</small>
              </label>
              <div className="jobbot-form-row jobbot-job-details-row">
                <label>
                  <span>Job title <span className="optional-label">Optional</span></span>
                  <input
                    maxLength={300}
                    onChange={(event) => updateForm("title", event.target.value)}
                    placeholder="Associate Software Engineer"
                    value={form.title}
                  />
                </label>
                <label>
                  <span>Company <span className="optional-label">Optional</span></span>
                  <input
                    maxLength={300}
                    onChange={(event) => updateForm("company", event.target.value)}
                    placeholder="Company name"
                    value={form.company}
                  />
                </label>
              </div>
              {form.url ? (
                <label>
                  <span>Target role <span className="optional-label">Optional</span></span>
                  <input
                    maxLength={300}
                    onChange={(event) => updateForm("keywords", event.target.value)}
                    placeholder="Leave blank to use the job title"
                    value={form.keywords}
                  />
                  <small>For URL preparation, job title is used when the target role is blank.</small>
                </label>
              ) : (
                <label>
                  <span>Target role <span className="optional-label">Optional</span></span>
                  <input
                    maxLength={300}
                    onChange={(event) => updateForm("keywords", event.target.value)}
                    placeholder="Use the saved resume role"
                    value={form.keywords}
                  />
                  <small>Leave blank to use the saved target role.</small>
                </label>
              )}
              <label>
                <span>Job description <span className="optional-label">Optional</span></span>
                <textarea
                  maxLength={50000}
                  onChange={(event) => updateForm("description", event.target.value)}
                  placeholder="Paste the job description here. This can replace the text if the URL is a listing page or is blocked."
                  rows={10}
                  value={form.description}
                />
                <small>When supplied, this description is used directly; you do not need to edit jd.txt.</small>
              </label>
            </>
          ) : null}

          {["LINKEDIN_SEARCH", "LINKEDIN_APPLY", "GOOGLE_JOBS"].includes(form.action) ? (
            <>
              <label>
                <span>Job titles or keywords <span className="optional-label">Optional</span></span>
                <input
                  maxLength={300}
                  onChange={(event) => updateForm("keywords", event.target.value)}
                  placeholder="Use saved keywords from settings/job-search.yaml"
                  value={form.keywords}
                />
                <small>Enter comma-separated roles to override saved search keywords.</small>
                {googleKeywordIsUrl ? (
                  <small className="jobbot-google-note" role="alert">
                    This looks like a job URL. Select “Build a targeted resume from a job URL” instead.
                  </small>
                ) : null}
              </label>
              <div className="jobbot-form-row">
                <label>
                  <span>Location <span className="optional-label">Optional</span></span>
                  <input
                    maxLength={120}
                    onChange={(event) => updateForm("location", event.target.value)}
                    placeholder="Use saved location"
                    value={form.location}
                  />
                </label>
                <label>
                  <span>Maximum jobs <span className="optional-label">Optional</span></span>
                  <input
                    min={1}
                    onChange={(event) => updateForm("limit", event.target.value === "" ? null : Number(event.target.value))}
                    placeholder="Saved limit"
                    type="number"
                    value={form.limit ?? ""}
                  />
                </label>
              </div>
              {form.action !== "GOOGLE_JOBS" ? (
                <label>
                  <span>Posted within <span className="optional-label">Optional</span></span>
                  <select
                    onChange={(event) => updateForm("posted", event.target.value)}
                    value={form.posted}
                  >
                    <option value="">Use saved preference</option>
                    {POSTED_OPTIONS.map(([value, label]) => (
                      <option key={value} value={value}>{label}</option>
                    ))}
                  </select>
                </label>
              ) : null}
            </>
          ) : null}

          {["LINKEDIN_SEARCH", "LINKEDIN_APPLY"].includes(form.action) ? (
            <div className="jobbot-safety-box">
              <label className="jobbot-checkbox">
                <input
                  checked={form.dryRun}
                  onChange={(event) => setForm((current) => ({
                    ...current,
                    dryRun: event.target.checked,
                    confirmSubmission: false,
                  }))}
                  type="checkbox"
                />
                <span>
                  <strong>Dry run (recommended)</strong>
                  <small>Prepare applications and fill Easy Apply forms without clicking Submit.</small>
                </span>
              </label>
              {!form.dryRun ? (
                <label className="jobbot-checkbox live-confirm">
                  <input
                    checked={form.confirmSubmission}
                    onChange={(event) => updateForm("confirmSubmission", event.target.checked)}
                    type="checkbox"
                  />
                  <span>
                    <strong>Confirm live submissions</strong>
                    <small>This can submit real applications using your saved profile.</small>
                  </span>
                </label>
              ) : null}
            </div>
          ) : null}

          {form.action === "GOOGLE_JOBS" ? (
            <div className="jobbot-safety-box">
              <label className="jobbot-checkbox">
                <input
                  checked={form.dryRun}
                  onChange={(event) => updateForm("dryRun", event.target.checked)}
                  type="checkbox"
                />
                <span>
                  <strong>Dry run (discovery only)</strong>
                  <small>Leave checked to list matches without creating resumes or cover letters.</small>
                </span>
              </label>
            </div>
          ) : null}

          {form.action === "PREPARE_CSV_BATCH" ? (
            <div className="jobbot-csv-format">
              <strong>Does the file exist?</strong>
              <small>
                Make sure <code>Jobs.csv</code> exists at <code>jobbot/data/Jobs.csv</code>
                and contains the following header format:
              </small>
              <code className="jobbot-csv-header">
                Link,Role,Region,Company,Mode,Experience,Skills,Missing,Salary,Posted,Deadline,Source,Location,Status,Applied Date
              </code>
            </div>
          ) : null}

          {error ? <div className="inline-error" role="alert">{error}</div> : null}
          <button
            className="button button-primary jobbot-run-button"
            disabled={submitting || !!activeTask || googleKeywordIsUrl}
            type="submit"
          >
            {submitting ? "Starting…" : activeTask ? "A task is already running" : "Start workflow"}
            <span aria-hidden="true">→</span>
          </button>
        </form>
      </section>
    </main>
  );
}
