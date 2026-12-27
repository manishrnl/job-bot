import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import {
  cancelTask,
  completeLoginTask,
  getTask,
  getTasks,
} from "../api";
import { PageHeading } from "../components/PageHeading";

function isActive(task) {
  return ["QUEUED", "STARTING", "RUNNING", "CANCELLING"].includes(task.status);
}

function logLevel(line) {
  if (/TRACE|DEBUG/i.test(line)) return "debug";
  if (/ERROR|FATAL|CRITICAL/i.test(line)) return "error";
  if (/WARN(?:ING)?/i.test(line)) return "warn";
  if (/SUCCESS|APPLIED/i.test(line)) return "success";
  if (/SKIP/i.test(line)) return "skip";
  if (/INFO/i.test(line)) return "info";
  return "plain";
}

export function JobBotTerminalPage() {
  const { id } = useParams();
  const terminalRef = useRef(null);
  const [task, setTask] = useState(null);
  const [error, setError] = useState("");
  const [fontSize, setFontSize] = useState(() => {
    const stored = Number(localStorage.getItem("jobbot-terminal-font-size"));
    return stored >= 11 && stored <= 20 ? stored : 14;
  });
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    localStorage.setItem("jobbot-terminal-font-size", String(fontSize));
  }, [fontSize]);

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        let latest = null;
        if (id) {
          latest = await getTask(id);
        } else {
          const tasks = await getTasks();
          latest = tasks.find(isActive) ?? tasks[0] ?? null;
        }
        if (active) {
          setTask(latest);
          setError("");
        }
      } catch (reason) {
        if (active) setError(reason instanceof Error ? reason.message : "Could not load task output.");
      }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 1200);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [id]);

  useEffect(() => {
    const terminal = terminalRef.current;
    if (terminal) terminal.scrollTop = terminal.scrollHeight;
  }, [task?.logs.length]);

  const runAction = async (action) => {
    if (!task) return;
    setError("");
    try {
      setTask(await action(task.id));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update this task.");
    }
  };

  return (
    <main className="jobbot-page jobbot-terminal-page">
      <PageHeading
        actions={
          null
        }
        description="Live and persisted terminal output for one JobBot task."
        eyebrow="JOBBOT TERMINAL"
        title={task?.action ? `${task.action.replaceAll("_", " ")} terminal` : "JobBot terminal"}
      />

      <section className="interactive-card terminal-page-card">
        {error ? <div className="inline-warning" role="alert">{error}</div> : null}
        {task ? (
          <>
            <div className="active-task-meta terminal-task-meta">
              <div>
                <strong>{task.status}{task.exitCode !== null ? ` · exit ${task.exitCode}` : ""}</strong>
                <small>{task.command}</small>
              </div>
              <div className="terminal-task-actions">
                {task.action === "LINKEDIN_LOGIN" && task.status === "RUNNING" ? (
                  <button className="button button-secondary small-button" onClick={() => void runAction(completeLoginTask)} type="button">
                    Finish sign-in
                  </button>
                ) : null}
                {isActive(task) ? (
                  <button className="button button-secondary small-button" onClick={() => void runAction(cancelTask)} type="button">
                    Stop task
                  </button>
                ) : null}
              </div>
            </div>
            <div className="task-terminal-toolbar">
              <span>🖥️ Console output</span>
              <div className="task-terminal-controls">
                <button disabled={fontSize <= 11} onClick={() => setFontSize((size) => Math.max(11, size - 1))} type="button">A−</button>
                <span>{fontSize}px</span>
                <button disabled={fontSize >= 20} onClick={() => setFontSize((size) => Math.min(20, size + 1))} type="button">A+</button>
                <button onClick={() => setExpanded((value) => !value)} type="button">
                  {expanded ? "↙ Compact" : "⛶ Expand"}
                </button>
                <button onClick={() => {
                  if (terminalRef.current) terminalRef.current.scrollTop = terminalRef.current.scrollHeight;
                }} type="button">⬇ Latest</button>
              </div>
            </div>
            <div
              aria-live="polite"
              className={`task-log terminal-task-log${expanded ? " task-log-expanded" : ""}`}
              ref={terminalRef}
              role="log"
              style={{ fontSize: `${fontSize}px` }}
            >
              {task.logs.length ? task.logs.map((line, index) => (
                <div className={`task-log-line log-${logLevel(line)}`} key={`${index}-${line}`}>{line}</div>
              )) : <div className="task-log-line log-plain">Waiting for JobBot output…</div>}
            </div>
          </>
        ) : (
          <div className="task-empty">
            <span aria-hidden="true">◇</span>
            <strong>No active or selected task</strong>
            <small>Start a workflow or open a run from history.</small>
          </div>
        )}
      </section>
    </main>
  );
}
