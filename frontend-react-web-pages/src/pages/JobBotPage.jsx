import { useEffect, useMemo, useRef, useState } from "react";
import {
  cancelTask,
  completeLoginTask,
  getTasks,
  startTask,
} from "../api";
import { PageHeading } from "../components/PageHeading";

const ACTIONS = [
  {
    id: "LINKEDIN_SEARCH",
    label: "Scrape Jobs from LinkedIn",
    description: "Discover matching jobs without submitting applications.",
  },
  {
    id: "LINKEDIN_APPLY",
    label: "LinkedIn apply",
    description: "Run the LinkedIn bot; live submission requires an extra confirmation.",
  },
  {
    id: "GOOGLE_JOBS",
    label: "Scrape jobs from Google",
    description: "Discover jobs or prepare documents for manual applications.",
  },
  {
    id: "BUILD_RESUME",
    label: "Build a targeted resume from a job URL",
    description: "Read a job posting and tailor your resume to that role.",
  },
  {
    id: "LINKEDIN_LOGIN",
    label: "Sign in to LinkedIn",
    description: "Open the bot's browser session, then confirm here when sign-in is complete.",
  },
];

const EMPTY_REQUEST = {
  action: "LINKEDIN_SEARCH",
  keywords: "",
  url: "",
  location: "",
  limit: null,
  posted: "",
  dryRun: true,
  confirmSubmission: false,
};

function isActive(task) {
  return ["QUEUED", "STARTING", "RUNNING", "CANCELLING"].includes(task.status);
}

function formatTime(value) {
  if (!value) return "Just now";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : date.toLocaleString();
}

function storedTerminalFontSize() {
  const size = Number(localStorage.getItem("jobbot-terminal-font-size"));
  return Number.isFinite(size) && size >= 11 && size <= 20 ? size : 14;
}

function logLevel(line) {
  const match = line.match(/\b(TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|CRITICAL|SKIP|SUCCESS)\b/i);
  if (match) return match[1].toLowerCase().replace("warning", "warn");
  if (/^\s*(AI:|Search:|Done:)/i.test(line)) return "info";
  return "plain";
}

function isJobUrl(value) {
  return /^https?:\/\//i.test(value.trim());
}

function TaskLogLine({ line }) {
  const timestamped = line.match(
    /^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})\s+(TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|CRITICAL|SKIP|SUCCESS)\b(.*)$/i,
  );
  const level = timestamped
    ? timestamped[2].toLowerCase().replace("warning", "warn")
    : logLevel(line);

  return (
    <div className={`task-log-line log-${level}`}>
      {timestamped ? (
        <>
          <span className="task-log-timestamp">{timestamped[1]}</span>{" "}
          <span className="task-log-level">{timestamped[2]}</span>
          {timestamped[3]}
        </>
      ) : line || "\u00a0"}
    </div>
  );
}

export function JobBotPage() {
  const [form, setForm] = useState(EMPTY_REQUEST);
  const [tasks, setTasks] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [selectedTaskId, setSelectedTaskId] = useState(null);
  const [terminalFontSize, setTerminalFontSize] = useState(storedTerminalFontSize);
  const [terminalExpanded, setTerminalExpanded] = useState(false);
  const terminalRef = useRef(null);
  const followTerminalRef = useRef(true);
  const activeTask = useMemo(() => tasks.find(isActive) ?? null, [tasks]);
  const displayedTask = activeTask
    ?? tasks.find((task) => task.id === selectedTaskId)
    ?? tasks[0]
    ?? null;
  const selectedAction = ACTIONS.find((action) => action.id === form.action);
  const postedOptions = form.action === "GOOGLE_JOBS"
    ? [["1h", "1 hour"], ["24h", "24 hours"], ["1w", "1 week"]]
    : [["30m", "30 minutes"], ["1h", "1 hour"], ["6h", "6 hours"], ["24h", "24 hours"], ["3d", "3 days"], ["1w", "1 week"]];
  const googleKeywordIsUrl = form.action === "GOOGLE_JOBS" && isJobUrl(form.keywords);
  const latestLog = displayedTask?.logs[displayedTask.logs.length - 1];

  useEffect(() => {
    localStorage.setItem("jobbot-terminal-font-size", String(terminalFontSize));
  }, [terminalFontSize]);

  useEffect(() => {
    const terminal = terminalRef.current;
    if (terminal && followTerminalRef.current) {
      terminal.scrollTop = terminal.scrollHeight;
    }
  }, [displayedTask?.id, displayedTask?.logs.length, latestLog]);

  const jumpToLatestLog = () => {
    followTerminalRef.current = true;
    const terminal = terminalRef.current;
    if (terminal) terminal.scrollTo({ top: terminal.scrollHeight, behavior: "smooth" });
  };

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const latest = await getTasks();
        if (active) {
          setTasks(latest.slice().reverse());
          setError("");
        }
      } catch (reason) {
        if (active) {
          setError(reason instanceof Error ? reason.message : "Could not load task history.");
        }
      } finally {
        if (active) setLoading(false);
      }
    };

    void refresh();
    const timer = window.setInterval(() => void refresh(), 1200);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const updateForm = (key, value) => {
    setForm((current) => ({ ...current, [key]: value }));
  };

  const submit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const task = await startTask(form);
      setSelectedTaskId(task.id);
      setTasks((current) => [task, ...current.filter((item) => item.id !== task.id)]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not start this JobBot task.");
    } finally {
      setSubmitting(false);
    }
  };

  const runTaskAction = async (action) => {
    if (!activeTask) return;
    setError("");
    try {
      const updated = await action(activeTask.id);
      setTasks((current) => current.map((task) => task.id === updated.id ? updated : task));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update this task.");
    }
  };

  return (
    <main className="jobbot-page">
      <PageHeading
        description="Run your familiar JobBot commands from a controlled local interface."
        eyebrow="JOBBOT CONTROL ROOM"
        title="Run a workflow"
      />
      <div className="jobbot-layout">
        <section className="interactive-card jobbot-form-card">
          <div className="jobbot-section-title">
            <span className="jobbot-section-icon" aria-hidden="true">✨</span>
            <div>
              <h2>Configure a task</h2>
              <p>{selectedAction?.description}</p>
            </div>
          </div>

          <div className="jobbot-settings-note" role="note">
            <span aria-hidden="true">⚙️</span>
            <span>
              Leave fields blank to use your saved settings. Anything you enter only overrides
              the setting for this run.
            </span>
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
                    autoComplete="url"
                    maxLength={2048}
                    onChange={(event) => updateForm("url", event.target.value)}
                    placeholder="https://company.com/careers/software-engineer"
                    type="url"
                    value={form.url}
                  />
                  <small>When provided, JobBot reads the posting and builds a targeted resume.</small>
                </label>
                <label>
                  <span>Target role <span className="optional-label">Optional</span></span>
                  <input
                    maxLength={300}
                    onChange={(event) => updateForm("keywords", event.target.value)}
                    placeholder="Use the job title or saved resume role"
                    value={form.keywords}
                  />
                  <small>Leave blank to use the job title from the URL or your saved resume role.</small>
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
                      onChange={(event) => {
                        const value = event.target.value;
                        updateForm("limit", value === "" ? null : Number(value));
                      }}
                      placeholder="Saved limit"
                      type="number"
                      value={form.limit ?? ""}
                    />
                  </label>
                </div>

                <label>
                  <span>Posted within <span className="optional-label">Optional</span></span>
                  <select
                    onChange={(event) => updateForm("posted", event.target.value)}
                    value={form.posted}
                  >
                    <option value="">Use saved preference</option>
                    {postedOptions.map(([value, label]) => (
                      <option key={value} value={value}>{label}</option>
                    ))}
                  </select>
                </label>
              </>
            ) : null}

            {form.action === "LINKEDIN_APPLY" ? (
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
                    <small>Search and process jobs without clicking Submit.</small>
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
                      <small>This can submit real job applications using your saved profile.</small>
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
                    onChange={(event) => setForm((current) => ({
                      ...current,
                      dryRun: event.target.checked,
                    }))}
                    type="checkbox"
                  />
                  <span>
                    <strong>Dry run (discovery only)</strong>
                    <small>Leave checked to list matches without creating resumes or cover letters.</small>
                  </span>
                </label>
                {!form.dryRun ? (
                  <small className="jobbot-google-note">
                    Creates local application materials for qualified jobs. Google Jobs does not submit
                    applications; apply manually using the generated documents.
                  </small>
                ) : null}
              </div>
            ) : null}

            {error ? <div className="inline-warning" role="alert">{error}</div> : null}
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

        <section className="interactive-card task-panel">
          <div className="task-panel-heading">
            <div>
              <span className="eyebrow">EXECUTION</span>
              <h2>Task activity</h2>
            </div>
            <span className={`task-status-pill ${activeTask ? "is-running" : "is-idle"}`}>
              <i />{activeTask ? "IN PROGRESS" : "READY"}
            </span>
          </div>

          {displayedTask ? (
            <div className="active-task">
              <div className="active-task-meta">
                <div>
                  <strong>
                    {ACTIONS.find((action) => action.id === displayedTask.action)?.label}
                    {" · "}{displayedTask.status}
                  </strong>
                  <small>{displayedTask.command}</small>
                </div>
                {activeTask?.id === displayedTask.id && displayedTask.action === "LINKEDIN_LOGIN" && displayedTask.status === "RUNNING" ? (
                  <button className="button button-secondary small-button" onClick={() => void runTaskAction(completeLoginTask)} type="button">
                    Finish sign-in
                  </button>
                ) : activeTask?.id === displayedTask.id ? (
                  <button
                    className="button button-secondary small-button"
                    disabled={activeTask.status === "CANCELLING"}
                    onClick={() => void runTaskAction(cancelTask)}
                    type="button"
                  >
                    Stop task
                  </button>
                ) : null}
              </div>
              <div className="task-terminal-toolbar">
                <span>🖥️ Console output</span>
                <div className="task-terminal-controls">
                  <button
                    aria-label="Decrease terminal text size"
                    disabled={terminalFontSize <= 11}
                    onClick={() => setTerminalFontSize((size) => Math.max(11, size - 1))}
                    title="Decrease terminal text size"
                    type="button"
                  >
                    A−
                  </button>
                  <span>{terminalFontSize}px</span>
                  <button
                    aria-label="Increase terminal text size"
                    disabled={terminalFontSize >= 20}
                    onClick={() => setTerminalFontSize((size) => Math.min(20, size + 1))}
                    title="Increase terminal text size"
                    type="button"
                  >
                    A+
                  </button>
                  <button
                    aria-expanded={terminalExpanded}
                    onClick={() => setTerminalExpanded((expanded) => !expanded)}
                    title={terminalExpanded ? "Use a compact terminal" : "Expand terminal"}
                    type="button"
                  >
                    {terminalExpanded ? "↙ Compact" : "⛶ Expand"}
                  </button>
                  <button onClick={jumpToLatestLog} title="Scroll to the latest output" type="button">
                    ⬇ Latest
                  </button>
                </div>
              </div>
              <div
                aria-live="polite"
                className={`task-log${terminalExpanded ? " task-log-expanded" : ""}`}
                onScroll={(event) => {
                  const element = event.currentTarget;
                  followTerminalRef.current =
                    element.scrollHeight - element.scrollTop - element.clientHeight < 48;
                }}
                ref={terminalRef}
                role="log"
                style={{ fontSize: `${terminalFontSize}px` }}
              >
                {displayedTask.logs.length
                  ? displayedTask.logs.map((line, index) => (
                    <TaskLogLine key={`${index}-${line}`} line={line} />
                  ))
                  : <TaskLogLine line="Waiting for JobBot output…" />}
              </div>
            </div>
          ) : null}

          {loading && !tasks.length ? <div className="task-empty">Loading task activity…</div> : null}
          {!loading && !tasks.length ? (
            <div className="task-empty">
              <span aria-hidden="true">◇</span>
              <strong>No runs yet</strong>
              <small>Choose a workflow to start your first task.</small>
            </div>
          ) : null}
          <div className="task-history">
            {tasks.filter((task) => task.id !== displayedTask?.id).map((task) => (
              <button
                aria-current={task.id === selectedTaskId ? "true" : undefined}
                className={`task-history-row${task.id === selectedTaskId ? " is-selected" : ""}`}
                key={task.id}
                onClick={() => setSelectedTaskId(task.id)}
                type="button"
              >
                <span className={`task-history-icon task-${task.status.toLowerCase()}`}>
                  {task.status === "SUCCEEDED" ? "✓" : task.status === "FAILED" ? "!" : "·"}
                </span>
                <div>
                  <strong>{ACTIONS.find((action) => action.id === task.action)?.label ?? task.action}</strong>
                  <small>{formatTime(task.finishedAt ?? task.startedAt)}</small>
                </div>
                <span className={`task-result task-${task.status.toLowerCase()}`}>{task.status}</span>
              </button>
            ))}
          </div>
        </section>
      </div>
    </main>
  );
}
