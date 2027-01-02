import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getTasks } from "../api";
import { PageHeading } from "../components/PageHeading";

const ACTION_LABELS = {
  LINKEDIN_SEARCH: "LinkedIn search",
  LINKEDIN_APPLY: "LinkedIn apply",
  GOOGLE_JOBS: "Google Jobs",
  BUILD_RESUME: "Build targeted resume",
  BUILD_RESUME_URL_JD: "Build targeted resume from URL + JD",
  PREPARE_CSV_BATCH: "CSV resume + cover letter batch",
  LINKEDIN_LOGIN: "LinkedIn sign-in",
};

function formatTime(value) {
  if (!value) return "Not recorded";
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : date.toLocaleString();
}

export function JobBotHistoryPage() {
  const navigate = useNavigate();
  const [tasks, setTasks] = useState([]);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("ALL");
  const [error, setError] = useState("");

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
        if (active) setError(reason instanceof Error ? reason.message : "Could not load run history.");
      }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 5000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const filtered = useMemo(() => tasks.filter((task) => {
    const statusMatch = status === "ALL" || task.status === status;
    const text = `${task.action} ${task.command} ${task.status} ${task.logs.join(" ")}`.toLowerCase();
    return statusMatch && (!query.trim() || text.includes(query.trim().toLowerCase()));
  }), [tasks, query, status]);

  return (
    <main className="jobbot-page jobbot-history-page">
      <PageHeading
        actions={
          null
        }
        description="Timestamped and persisted JobBot task runs with complete terminal logs."
        eyebrow="JOBBOT HISTORY"
        title="Run history"
      />

      <section className="interactive-card history-card">
        <div className="history-toolbar">
          <input
            aria-label="Search run history"
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search command, workflow, status, or terminal text…"
            value={query}
          />
          <select aria-label="Filter run status" onChange={(event) => setStatus(event.target.value)} value={status}>
            <option value="ALL">All statuses</option>
            <option value="SUCCEEDED">Succeeded</option>
            <option value="FAILED">Failed</option>
            <option value="RUNNING">Running</option>
            <option value="CANCELLED">Cancelled</option>
            <option value="QUEUED">Queued</option>
          </select>
        </div>
        {error ? <div className="inline-error" role="alert">{error}</div> : null}
        {filtered.length ? (
          <div className="history-list">
            {filtered.map((task) => (
              <button
                className="history-row"
                key={task.id}
                onClick={() => navigate(`/jobbot/terminal/${task.id}`)}
                type="button"
              >
                <span className={`task-history-icon task-${task.status.toLowerCase()}`}>
                  {task.status === "SUCCEEDED" ? "✓" : task.status === "FAILED" ? "!" : "·"}
                </span>
                <div className="history-row-main">
                  <strong>{ACTION_LABELS[task.action] ?? task.action}</strong>
                  <small>{task.command}</small>
                  <small>{task.logs.length} terminal line(s)</small>
                </div>
                <div className="history-row-meta">
                  <span className={`task-result task-${task.status.toLowerCase()}`}>{task.status}</span>
                  <small>Started {formatTime(task.startedAt)}</small>
                  <small>{task.finishedAt ? `Finished ${formatTime(task.finishedAt)}` : "Still running"}</small>
                </div>
              </button>
            ))}
          </div>
        ) : (
          <div className="task-empty">
            <span aria-hidden="true">◇</span>
            <strong>No matching runs</strong>
            <small>Start a workflow or adjust the history filters.</small>
          </div>
        )}
      </section>
    </main>
  );
}
