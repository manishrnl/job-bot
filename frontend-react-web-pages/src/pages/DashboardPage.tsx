import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getDashboard } from "../api";
import { ErrorState, LoadingState } from "../components/LoadingState";
import { ScoreBadge, StatusBadge } from "../components/StatusBadge";
import {
  findRowHeader,
  formatDate,
  formatUpdated,
  isResumeHeader,
  normalizeHeader,
  resumeUrl,
  textValue,
} from "../utils";
import type { ApplicationRow, DashboardData, StatusMix } from "../types";

type FeedFilter = "ALL" | "Applied" | "Pending" | "Error" | "Excluded" | "Other";

const FEED_FILTERS: FeedFilter[] = ["ALL", "Applied", "Pending", "Error", "Excluded", "Other"];

function isInGroup(status: string, filter: FeedFilter): boolean {
  const value = status.trim().toLowerCase();
  if (filter === "ALL") return true;
  if (filter === "Pending") {
    return ["apply manually", "draft-saved", "draft-local", "pending"].includes(value);
  }
  if (filter === "Error") {
    return ["error", "stuck", "login error", "invalid url"].includes(value);
  }
  if (filter === "Excluded") {
    return ["excluded", "low-fit", "low fit", "low-match", "low match"].includes(value);
  }
  if (filter === "Other") {
    return ![
      "applied",
      "apply manually",
      "draft-saved",
      "draft-local",
      "pending",
      "error",
      "stuck",
      "login error",
      "invalid url",
      "excluded",
      "low-fit",
      "low fit",
      "low-match",
      "low match",
    ].includes(value);
  }
  return value === filter.toLowerCase();
}

function shortJobLink(url: string): string {
  try {
    const parsed = new URL(url);
    const parts = parsed.pathname.split("/").filter(Boolean);
    return parts.slice(-2).join("/") || parsed.hostname;
  } catch {
    return url;
  }
}

function KpiCard({
  label,
  value,
  subtitle,
  badge,
  accent,
  filter,
}: {
  label: string;
  value: string | number;
  subtitle: string;
  badge?: string;
  accent: string;
  filter?: string;
}) {
  const content = (
    <>
      <div className="kpi-top">
        <span className="kpi-title">{label}</span>
        {badge ? <span className="kpi-badge">{badge}</span> : null}
      </div>
      <div className="kpi-value">{value}</div>
      <div className="kpi-sub">
        <span>{subtitle}</span>
        {filter ? <span className="kpi-action">View jobs ↗</span> : null}
      </div>
    </>
  );
  const className = `interactive-card kpi-card accent-${accent}`;
  if (filter) {
    return (
      <Link className={className} to={`/applications?filter=${encodeURIComponent(filter)}`}>
        {content}
      </Link>
    );
  }
  return <article className={className}>{content}</article>;
}

function DailyVelocity({ data }: { data: DashboardData["dailyVelocity"] }) {
  const max = Math.max(1, ...data.map((day) => day.total));
  return (
    <article className="interactive-card panel-card analytics-panel">
      <div className="panel-header">
        <div>
          <h2 className="panel-title">Daily Application Velocity</h2>
          <span className="panel-meta">Jobs recorded · last 7 days</span>
        </div>
        <span className="panel-icon panel-icon-blue" aria-hidden="true">↗</span>
      </div>
      <div className="bar-chart-area" role="img" aria-label="Daily jobs recorded over the last seven days">
        {data.map((day) => {
          const height = day.total ? Math.max(8, (day.total / max) * 100) : 3;
          return (
            <div
              className="bar-col"
              key={day.date}
              title={`${formatDate(day.date)}: ${day.total} jobs (${day.applied} applied)`}
            >
              <span className="bar-val">{day.total}</span>
              <div className="bar-track">
                <div className="bar-fill" style={{ height: `${height}%` }} />
              </div>
            </div>
          );
        })}
      </div>
      <div className="bar-labels">
        {data.map((day) => <span key={day.date}>{day.label}</span>)}
      </div>
      <div className="chart-footnote">
        <span><i className="legend-dot dot-blue" /> All jobs</span>
        <span>Applied totals are shown in the KPI cards</span>
      </div>
    </article>
  );
}

function StatusDonut({ data, total }: { data: StatusMix[]; total: number }) {
  const circumference = 2 * Math.PI * 68;
  const [active, setActive] = useState<StatusMix | null>(null);
  let offset = 0;
  const segments = data.map((item) => {
    const length = total > 0 ? (item.count / total) * circumference : 0;
    const segment = { ...item, length, offset };
    offset += length;
    return segment;
  });
  const navigate = useNavigate();

  const openFilter = (status: string) => {
    navigate(`/applications?filter=${encodeURIComponent(status)}`);
  };

  return (
    <article className="interactive-card panel-card analytics-panel">
      <div className="panel-header">
        <div>
          <h2 className="panel-title">Pipeline Status Mix</h2>
          <span className="panel-meta">Grouped from current Excel statuses</span>
        </div>
        <span className="panel-icon panel-icon-violet" aria-hidden="true">◌</span>
      </div>
      <div className="doughnut-wrapper">
        <div className="svg-donut-box">
          <svg className="svg-donut" viewBox="0 0 180 180" role="img" aria-label="Application status mix">
            <circle className="donut-track" cx="90" cy="90" r="68" />
            {segments.map((segment) => segment.count > 0 ? (
              <circle
                className="donut-segment"
                key={segment.status}
                cx="90"
                cy="90"
                r="68"
                stroke={segment.color}
                strokeDasharray={`${segment.length} ${circumference - segment.length}`}
                strokeDashoffset={-segment.offset}
                onMouseEnter={() => setActive(segment)}
                onMouseLeave={() => setActive(null)}
              />
            ) : null)}
          </svg>
          <div className="donut-center-text">
            <strong>{active ? active.count : total.toLocaleString()}</strong>
            <span>{active ? active.status : "Total Jobs"}</span>
          </div>
        </div>
        <ul className="legend-list">
          {data.map((item) => (
            <li key={item.status}>
              <button
                className="legend-button"
                type="button"
                onClick={() => openFilter(item.status)}
                onMouseEnter={() => setActive(item)}
                onMouseLeave={() => setActive(null)}
                title={`Show ${item.status.toLowerCase()} applications`}
              >
                <span className="legend-left">
                  <i className="legend-dot" style={{ backgroundColor: item.color }} />
                  {item.status}
                </span>
                <span className="legend-count">{item.count.toLocaleString()}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </article>
  );
}

function FitBreakdown({ data }: { data: DashboardData["fitTiers"] }) {
  const colors = ["#10b981", "#3b82f6", "#94a3b8"];
  return (
    <article className="interactive-card panel-card analytics-panel">
      <div className="panel-header">
        <div>
          <h2 className="panel-title">Fit &amp; ATS Score Tiers</h2>
          <span className="panel-meta">Fit score distribution</span>
        </div>
        <span className="panel-icon panel-icon-green" aria-hidden="true">◎</span>
      </div>
      <div className="fit-bars-wrap">
        {data.map((tier, index) => (
          <div className="fit-row" key={tier.label} title={`${tier.count} jobs · ${tier.percent}%`}>
            <div className="fit-row-top">
              <span>{tier.label}</span>
              <span className="fit-count">{tier.count} jobs ({tier.percent}%)</span>
            </div>
            <div className="fit-track">
              <div
                className="fit-progress"
                style={{ width: `${tier.percent}%`, background: colors[index] }}
              />
            </div>
          </div>
        ))}
        {data.every((tier) => tier.count === 0) ? (
          <div className="chart-empty">Fit scores will appear when numeric values are available.</div>
        ) : null}
      </div>
    </article>
  );
}

function RecentJobs({ rows }: { rows: ApplicationRow[] }) {
  const [filter, setFilter] = useState<FeedFilter>("ALL");
  const [search, setSearch] = useState("");
  const filtered = useMemo(() => rows.filter((row) => {
    const statusHeader = findRowHeader(row, ["status", "application status"]);
    const status = String(statusHeader ? row.values[statusHeader] ?? "" : "");
    const hasFilter = isInGroup(status, filter);
    const hasSearch = !search.trim() || Object.values(row.values)
      .some((value) => String(value ?? "").toLowerCase().includes(search.trim().toLowerCase()));
    return hasFilter && hasSearch;
  }), [filter, rows, search]);

  return (
    <section className="interactive-card panel-card recent-panel">
      <div className="table-toolbar">
        <div>
          <h2 className="panel-title">Recently Processed Jobs</h2>
          <span className="panel-meta">Live feed from applications.xlsm</span>
        </div>
        <div className="filter-pills" role="group" aria-label="Filter recent jobs by status">
          {FEED_FILTERS.map((item) => (
            <button
              className={`filter-btn${filter === item ? " active" : ""}`}
              key={item}
              onClick={() => setFilter(item)}
              type="button"
            >
              {item === "ALL" ? "All" : item}
            </button>
          ))}
        </div>
        <input
          aria-label="Search recent jobs"
          className="search-box recent-search"
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search title, company, or note…"
          value={search}
        />
      </div>
      <RecentTable rows={filtered} />
      <div className="recent-footer">
        <span>Showing {filtered.length} of the latest {rows.length} jobs</span>
        <Link className="text-link" to="/applications">Open full application table ↗</Link>
      </div>
    </section>
  );
}

function RecentTable({ rows }: { rows: ApplicationRow[] }) {
  const headers = rows[0] ? Object.keys(rows[0].values) : [];
  const titleHeader = findHeaderForRows(headers, ["job title", "title", "position"]);
  const companyHeader = findHeaderForRows(headers, ["company", "employer"]);
  const urlHeader = findHeaderForRows(headers, ["linkedin job", "job link", "job url", "url", "link"]);
  const statusHeader = findHeaderForRows(headers, ["status", "application status"]);
  const resumeHeader = findHeaderForRows(headers, ["resume pdf", "resume", "cv"]);
  const scoreHeader = findHeaderForRows(headers, ["ats score", "score"]);
  const fitHeader = findHeaderForRows(headers, ["fit", "fit score"]);
  const dateHeader = findHeaderForRows(headers, ["date", "when", "applied date"]);
  const noteHeader = findHeaderForRows(headers, ["note", "notes", "reason"]);
  const visibleHeaders = [
    titleHeader,
    urlHeader,
    statusHeader,
    resumeHeader,
    scoreHeader,
    fitHeader,
    dateHeader,
    noteHeader,
  ].filter((header): header is string => Boolean(header));

  if (!rows.length) {
    return <div className="empty-table">No recent applications match these filters.</div>;
  }

  return (
    <div className="feed-table-wrap">
      <table className="feed-table recent-table">
        <thead>
          <tr>{visibleHeaders.map((header) => <th key={header}>{header}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              {visibleHeaders.map((header) => {
                const value = row.values[header];
                const normalized = normalizeHeader(header);
                if (header === titleHeader) {
                  return (
                    <td className="job-title-cell" key={header}>
                      <span>{textValue(value)}</span>
                      {companyHeader ? <small>{textValue(row.values[companyHeader])}</small> : null}
                    </td>
                  );
                }
                if (header === urlHeader && row.links[header]) {
                  return (
                    <td key={header}>
                      <a
                        className="linkedin-link"
                        href={row.links[header]}
                        rel="noopener noreferrer"
                        target="_blank"
                        title="Open job listing in a new tab"
                      >
                        {shortJobLink(String(value || row.links[header]))} ↗
                      </a>
                    </td>
                  );
                }
                if (header === statusHeader) {
                  return <td key={header}><StatusBadge value={value} /></td>;
                }
                if (header === resumeHeader && isResumeHeader(header) && String(value || "").toLowerCase().endsWith(".pdf")) {
                  return (
                    <td key={header}>
                      <a className="pdf-chip" href={resumeUrl(row)} rel="noreferrer" target="_blank">
                        {String(value).split(/[\\/]/).pop()} ↗
                      </a>
                    </td>
                  );
                }
                if (header === scoreHeader) {
                  return <td key={header}><ScoreBadge kind="ats" value={value} /></td>;
                }
                if (header === fitHeader) {
                  return <td key={header}><ScoreBadge kind="fit" value={value} /></td>;
                }
                if (header === dateHeader) {
                  return <td className="date-cell" key={header}>{formatDate(value)}</td>;
                }
                return (
                  <td className={normalized === "note" ? "note-cell" : ""} key={header} title={String(value ?? "")}>
                    {textValue(value)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function findHeaderForRows(headers: string[], aliases: string[]): string | undefined {
  const wanted = new Set(aliases.map(normalizeHeader));
  return headers.find((header) => wanted.has(normalizeHeader(header)));
}

export function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const result = await getDashboard();
        if (active) {
          setData(result);
          setError("");
        }
      } catch (reason) {
        if (active) setError(reason instanceof Error ? reason.message : "Dashboard API unavailable.");
      }
    };
    void load();
    const timer = window.setInterval(() => void load(), 30_000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [retry]);

  if (!data && error) {
    return <ErrorState message={error} onRetry={() => setRetry((value) => value + 1)} />;
  }
  if (!data) return <LoadingState />;

  const { summary } = data;
  const appliedPercent = summary.total ? Math.round((summary.applied / summary.total) * 100) : 0;
  const pendingPercent = summary.total ? Math.round((summary.pending / summary.total) * 100) : 0;
  const errorPercent = summary.total ? Math.round((summary.errors / summary.total) * 100) : 0;
  const excludedPercent = summary.total ? Math.round((summary.excluded / summary.total) * 100) : 0;
  return (
    <main className="dashboard-main">
      <div className="overview-meta">
        <div>
          <span className="eyebrow">OVERVIEW</span>
          <p>Application performance and pipeline health at a glance.</p>
        </div>
        <span className="sync-chip">Updated {formatUpdated(data.lastUpdated)}</span>
      </div>

      <section className="kpi-grid-4" aria-label="Time and quality metrics">
        <KpiCard
          accent="blue"
          badge="Today"
          label="Applied Today"
          subtitle="Since midnight"
          value={summary.appliedToday}
        />
        <KpiCard
          accent="cyan"
          badge="Mon–Sun"
          label="Applied This Week"
          subtitle="Current week"
          value={summary.appliedThisWeek}
        />
        <KpiCard
          accent="indigo"
          badge={new Intl.DateTimeFormat(undefined, { month: "short", year: "numeric" }).format(new Date())}
          label="Applied This Month"
          subtitle="Monthly submissions"
          value={summary.appliedThisMonth}
        />
        <KpiCard
          accent="purple"
          badge={`${summary.total.toLocaleString()} jobs`}
          label="Average ATS Score"
          subtitle="Across numeric scores"
          value={summary.averageAts === null ? "—" : `${summary.averageAts}%`}
        />
      </section>

      <section className="kpi-grid-4" aria-label="Application status counts">
        <KpiCard
          accent="emerald"
          badge={`${appliedPercent}% of total`}
          filter="Applied"
          label="# Applied"
          subtitle="Submitted and confirmed"
          value={summary.applied}
        />
        <KpiCard
          accent="amber"
          badge={`${pendingPercent}% of total`}
          filter="Pending"
          label="# Pending"
          subtitle="Manual applications + drafts"
          value={summary.pending}
        />
        <KpiCard
          accent="red"
          badge={`${errorPercent}% of total`}
          filter="Error"
          label="# Error"
          subtitle="Error, stuck, or blocked"
          value={summary.errors}
        />
        <KpiCard
          accent="slate"
          badge={`${excludedPercent}% of total`}
          filter="Excluded"
          label="# Excluded"
          subtitle="Filtered by fit or rules"
          value={summary.excluded}
        />
      </section>

      <section className="charts-grid" aria-label="Application analytics">
        <DailyVelocity data={data.dailyVelocity} />
        <StatusDonut data={data.statusMix} total={summary.total} />
        <FitBreakdown data={data.fitTiers} />
      </section>

      <RecentJobs rows={data.recent} />
      {error ? <div className="inline-warning" role="status">{error} · Showing the last loaded data.</div> : null}
    </main>
  );
}
