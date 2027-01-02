import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getApplicationsVersion, getDashboard, invalidateDashboardCache } from "../api";
import { ErrorState, LoadingState } from "../components/LoadingState";
import { ScoreBadge, StatusBadge } from "../components/StatusBadge";
import { findRowHeader, formatDate, formatUpdated, isResumeHeader, normalizeHeader, resumeUrl, textValue, } from "../utils";
function isInGroup(status, filter) {
    const value = status.trim().toLowerCase();
    if (filter === "ALL")
        return true;
    return value === filter.toLowerCase();
}
function shortJobLink(url) {
    try {
        const parsed = new URL(url);
        const parts = parsed.pathname.split("/").filter(Boolean);
        return parts.slice(-2).join("/") || parsed.hostname;
    }
    catch {
        return url;
    }
}
function KpiCard({ label, value, subtitle, badge, accent, filter, }) {
    const content = (_jsxs(_Fragment, { children: [_jsxs("div", { className: "kpi-top", children: [_jsx("span", { className: "kpi-title", children: label }), badge ? _jsx("span", { className: "kpi-badge", children: badge }) : null] }), _jsx("div", { className: "kpi-value", children: value }), _jsxs("div", { className: "kpi-sub", children: [_jsx("span", { children: subtitle }), filter ? _jsx("span", { className: "kpi-action", children: "View jobs \u2197" }) : null] })] }));
    const className = `interactive-card kpi-card accent-${accent}`;
    if (filter) {
        return (_jsx(Link, { className: className, to: `/excel-applications?filter=${encodeURIComponent(filter)}`, children: content }));
    }
    return _jsx("article", { className: className, children: content });
}
function DailyVelocity({ data = [] }) {
    const max = Math.max(1, ...data.map((day) => day.total));
    return (_jsxs("article", {
        className: "interactive-card panel-card analytics-panel", children: [_jsxs("div", { className: "panel-header", children: [_jsxs("div", { children: [_jsx("h2", { className: "panel-title", children: "Daily Application Velocity" }), _jsx("span", { className: "panel-meta", children: "Jobs recorded \u00B7 last 7 days" })] }), _jsx("span", { className: "panel-icon panel-icon-blue", "aria-hidden": "true", children: "\u2197" })] }), _jsx("div", {
            className: "bar-chart-area", role: "img", "aria-label": "Daily jobs recorded over the last seven days", children: data.map((day) => {
                const height = day.total ? Math.max(8, (day.total / max) * 100) : 3;
                return (_jsxs("div", { className: "bar-col", title: `${formatDate(day.date)}: ${day.total} jobs (${day.applied} applied)`, children: [_jsx("span", { className: "bar-val", children: day.total }), _jsx("div", { className: "bar-track", children: _jsx("div", { className: "bar-fill", style: { height: `${height}%` } }) })] }, day.date));
            })
        }), _jsx("div", { className: "bar-labels", children: data.map((day) => _jsx("span", { children: day.label }, day.date)) }), _jsxs("div", { className: "chart-footnote", children: [_jsxs("span", { children: [_jsx("i", { className: "legend-dot dot-blue" }), " All jobs"] }), _jsx("span", { children: "Applied totals are shown in the KPI cards" })] })]
    }));
}
function StatusDonut({ data = [], total }) {
    const circumference = 2 * Math.PI * 68;
    const [active, setActive] = useState(null);
    let offset = 0;
    const segments = data.map((item) => {
        const length = total > 0 ? (item.count / total) * circumference : 0;
        const segment = { ...item, length, offset };
        offset += length;
        return segment;
    });
    const navigate = useNavigate();
    const openFilter = (status) => {
        navigate(`/excel-applications?filter=${encodeURIComponent(status)}`);
    };
    return (_jsxs("article", { className: "interactive-card panel-card analytics-panel", children: [_jsxs("div", { className: "panel-header", children: [_jsxs("div", { children: [_jsx("h2", { className: "panel-title", children: "Pipeline Status Mix" }), _jsx("span", { className: "panel-meta", children: "Grouped from current Excel statuses" })] }), _jsx("span", { className: "panel-icon panel-icon-violet", "aria-hidden": "true", children: "\u25CC" })] }), _jsxs("div", { className: "doughnut-wrapper", children: [_jsxs("div", { className: "svg-donut-box", children: [_jsxs("svg", { className: "svg-donut", viewBox: "0 0 180 180", role: "img", "aria-label": "Application status mix", children: [_jsx("circle", { className: "donut-track", cx: "90", cy: "90", r: "68" }), segments.map((segment) => segment.count > 0 ? (_jsx("circle", { className: "donut-segment", cx: "90", cy: "90", r: "68", stroke: segment.color, strokeDasharray: `${segment.length} ${circumference - segment.length}`, strokeDashoffset: -segment.offset, onMouseEnter: () => setActive(segment), onMouseLeave: () => setActive(null) }, segment.status)) : null)] }), _jsxs("div", { className: "donut-center-text", children: [_jsx("strong", { children: active ? active.count : total.toLocaleString() }), _jsx("span", { children: active ? active.status : "Total Jobs" })] })] }), _jsx("ul", { className: "legend-list", children: data.map((item) => (_jsx("li", { children: _jsxs("button", { className: "legend-button", type: "button", onClick: () => openFilter(item.status), onMouseEnter: () => setActive(item), onMouseLeave: () => setActive(null), title: `Show ${item.status.toLowerCase()} applications`, children: [_jsxs("span", { className: "legend-left", children: [_jsx("i", { className: "legend-dot", style: { backgroundColor: item.color } }), item.status] }), _jsx("span", { className: "legend-count", children: item.count.toLocaleString() })] }) }, item.status))) })] })] }));
}
function FitBreakdown({ data = [] }) {
    const colors = ["#10b981", "#3b82f6", "#94a3b8"];
    return (_jsxs("article", { className: "interactive-card panel-card analytics-panel", children: [_jsxs("div", { className: "panel-header", children: [_jsxs("div", { children: [_jsx("h2", { className: "panel-title", children: "Fit & ATS Score Tiers" }), _jsx("span", { className: "panel-meta", children: "Fit score distribution" })] }), _jsx("span", { className: "panel-icon panel-icon-green", "aria-hidden": "true", children: "\u25CE" })] }), _jsxs("div", { className: "fit-bars-wrap", children: [data.map((tier, index) => (_jsxs("div", { className: "fit-row", title: `${tier.count} jobs · ${tier.percent}%`, children: [_jsxs("div", { className: "fit-row-top", children: [_jsx("span", { children: tier.label }), _jsxs("span", { className: "fit-count", children: [tier.count, " jobs (", tier.percent, "%)"] })] }), _jsx("div", { className: "fit-track", children: _jsx("div", { className: "fit-progress", style: { width: `${tier.percent}%`, background: colors[index] } }) })] }, tier.label))), data.every((tier) => tier.count === 0) ? (_jsx("div", { className: "chart-empty", children: "Fit scores will appear when numeric values are available." })) : null] })] }));
}
function RecentJobs({ rows = [], statuses = ["All"] }) {
    const [filter, setFilter] = useState("ALL");
    const [search, setSearch] = useState("");
    const filtered = useMemo(() => rows.filter((row) => {
        const statusHeader = findRowHeader(row, ["status", "application status"]);
        const status = String(statusHeader ? row.values[statusHeader] ?? "" : "");
        const hasFilter = isInGroup(status, filter);
        const hasSearch = !search.trim() || Object.values(row.values)
            .some((value) => String(value ?? "").toLowerCase().includes(search.trim().toLowerCase()));
        return hasFilter && hasSearch;
    }), [filter, rows, search]);
    return (_jsxs("section", { className: "interactive-card panel-card recent-panel", children: [_jsxs("div", { className: "table-toolbar", children: [_jsxs("div", { children: [_jsx("h2", { className: "panel-title", children: "Recently Processed Jobs" }), _jsx("span", { className: "panel-meta", children: "Live feed from applications.xlsm" })] }), _jsx("div", { className: "filter-pills", role: "group", "aria-label": "Filter recent jobs by status", children: statuses.map((item) => (_jsx("button", { className: `filter-btn${filter.toLowerCase() === item.toLowerCase() ? " active" : ""}`, onClick: () => setFilter(item), type: "button", children: item === "All" ? "All" : item }, item))) }), _jsx("input", { "aria-label": "Search recent jobs", className: "search-box recent-search", onChange: (event) => setSearch(event.target.value), placeholder: "Search title, company, or note\u2026", value: search })] }), _jsx(RecentTable, { rows: filtered }), _jsxs("div", { className: "recent-footer", children: [_jsxs("span", { children: ["Showing ", filtered.length, " of the latest ", rows.length, " jobs"] }), _jsx(Link, { className: "text-link", to: "/excel-applications", children: "Open full application table \u2197" })] })] }));
}
function RecentTable({ rows }) {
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
    ].filter((header) => Boolean(header));
    if (!rows.length) {
        return _jsx("div", { className: "empty-table", children: "No recent applications match these filters." });
    }
    return (_jsx("div", {
        className: "feed-table-wrap", children: _jsxs("table", {
            className: "feed-table recent-table", children: [_jsx("thead", { children: _jsx("tr", { children: visibleHeaders.map((header) => _jsx("th", { children: header }, header)) }) }), _jsx("tbody", {
                children: rows.map((row) => (_jsx("tr", {
                    children: visibleHeaders.map((header) => {
                        const value = row.values[header];
                        const normalized = normalizeHeader(header);
                        if (header === titleHeader) {
                            return (_jsxs("td", { className: "job-title-cell", children: [_jsx("span", { children: textValue(value) }), companyHeader ? _jsx("small", { children: textValue(row.values[companyHeader]) }) : null] }, header));
                        }
                        if (header === urlHeader && row.links[header]) {
                            return (_jsx("td", { children: _jsxs("a", { className: "linkedin-link", href: row.links[header], rel: "noopener noreferrer", target: "_blank", title: "Open job listing in a new tab", children: [shortJobLink(String(value || row.links[header])), " \u2197"] }) }, header));
                        }
                        if (header === statusHeader) {
                            return _jsx("td", { children: _jsx(StatusBadge, { value: value }) }, header);
                        }
                        if (header === resumeHeader && isResumeHeader(header) && String(value || "").toLowerCase().endsWith(".pdf")) {
                            return (_jsx("td", { children: _jsxs("a", { className: "pdf-chip", href: resumeUrl(row), rel: "noreferrer", target: "_blank", children: [String(value).split(/[\\/]/).pop(), " \u2197"] }) }, header));
                        }
                        if (header === scoreHeader) {
                            return _jsx("td", { children: _jsx(ScoreBadge, { kind: "ats", value: value }) }, header);
                        }
                        if (header === fitHeader) {
                            return _jsx("td", { children: _jsx(ScoreBadge, { kind: "fit", value: value }) }, header);
                        }
                        if (header === dateHeader) {
                            return _jsx("td", { className: "date-cell", children: formatDate(value) }, header);
                        }
                        return (_jsx("td", { className: normalized === "note" ? "note-cell" : "", title: String(value ?? ""), children: textValue(value) }, header));
                    })
                }, row.id)))
            })]
        })
    }));
}
function findHeaderForRows(headers, aliases) {
    const wanted = new Set(aliases.map(normalizeHeader));
    return headers.find((header) => wanted.has(normalizeHeader(header)));
}
export function DashboardPage() {
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [retry, setRetry] = useState(0);
    const [excelUpdateAvailable, setExcelUpdateAvailable] = useState(false);
    const [refreshing, setRefreshing] = useState(false);
    useEffect(() => {
        let active = true;
        const load = async () => {
            try {
                const result = await getDashboard(retry > 0);
                if (active) {
                    setData(result);
                    setError("");
                }
            }
            catch (reason) {
                if (active)
                    setError(reason instanceof Error ? reason.message : "Dashboard API unavailable.");
            }
        };
        void load();
        return () => {
            active = false;
        };
    }, [retry]);
    useEffect(() => {
        if (!data) return;
        let active = true;
        const checkForUpdates = async () => {
            try {
                const latest = await getApplicationsVersion();
                if (active && latest.version && latest.version !== data.version) {
                    setExcelUpdateAvailable(true);
                }
            } catch {
                // The next polling attempt will retry without disrupting the page.
            }
        };
        void checkForUpdates();
        const timer = window.setInterval(() => void checkForUpdates(), 10000);
        return () => {
            active = false;
            window.clearInterval(timer);
        };
    }, [data]);
    const refreshDashboard = async () => {
        setRefreshing(true);
        setError("");
        invalidateDashboardCache();
        try {
            const result = await getDashboard(true);
            setData(result);
            setExcelUpdateAvailable(false);
            setError("");
        } catch (reason) {
            setError(reason instanceof Error ? reason.message : "Could not refresh dashboard data.");
        } finally {
            setRefreshing(false);
        }
    };
    if (!data && error) {
        return _jsx(ErrorState, { message: error, onRetry: () => setRetry((value) => value + 1) });
    }
    if (!data)
        return _jsx(LoadingState, {});
    const { summary } = data;
    const appliedPercent = summary.total ? Math.round((summary.applied / summary.total) * 100) : 0;
    const pendingPercent = summary.total ? Math.round((summary.pending / summary.total) * 100) : 0;
    const errorPercent = summary.total ? Math.round((summary.errors / summary.total) * 100) : 0;
    const excludedPercent = summary.total ? Math.round((summary.excluded / summary.total) * 100) : 0;



    
    return (
    _jsxs("main", {
      className: "dashboard-main",
      children: [
        excelUpdateAvailable
          ? _jsxs("div", {
              className: "excel-update-popup",
              role: "alert",
              "aria-live": "assertive",
              children: [
                _jsxs("div", {
                  children: [
                    _jsx("strong", { children: "New Excel data available" }),
                    _jsx("span", {
                      children: "Applications.xlsx was updated. Press Refresh to reload all Overview data.",
                    }),
                  ],
                }),
                _jsxs("div", {
                  className: "excel-update-actions",
                  children: [
                    _jsx("button", {
                      className: "button button-secondary",
                      disabled: refreshing,
                      onClick: () => setExcelUpdateAvailable(false),
                      type: "button",
                      children: "Later",
                    }),
                    _jsx("button", {
                      className: "button button-primary",
                      disabled: refreshing,
                      onClick: refreshDashboard,
                      type: "button",
                      children: refreshing ? "Refreshing..." : "Refresh now",
                    }),
                  ],
                }),
              ],
            })
          : null,
        _jsxs("div", {
          className: "overview-meta",
          children: [
            _jsxs("div", {
              children: [
                _jsx("span", { className: "eyebrow", children: "OVERVIEW" }),
                _jsx("p", {
                  children: "Application performance and pipeline health at a glance.",
                }),
              ],
            }),
            _jsxs("div", {
              className: "overview-sync-actions",
              children: [
                _jsxs("span", {
                  className: "sync-chip",
                  children: ["Updated ", formatUpdated(data.lastUpdated)],
                }),
                _jsx("button", {
                  className: "button button-secondary",
                  disabled: refreshing,
                  onClick: refreshDashboard,
                  type: "button",
                  title: "Refresh overview from applications.xlsm",
                  children: "\u21bb Refresh",
                }),
              ],
            }),
          ],
        }),
        _jsxs("section", {
          className: "kpi-grid-4",
          "aria-label": "Time and quality metrics",
          children: [
            _jsx(KpiCard, {
              accent: "blue",
              badge: "Today",
              label: "Applied Today",
              subtitle: "Since midnight",
              value: summary.appliedToday,
            }),
            _jsx(KpiCard, {
              accent: "cyan",
              badge: "Mon\u2013Sun",
              label: "Applied This Week",
              subtitle: "Current week",
              value: summary.appliedThisWeek,
            }),
            _jsx(KpiCard, {
              accent: "indigo",
              badge: new Intl.DateTimeFormat(undefined, {
                month: "short",
                year: "numeric",
              }).format(new Date()),
              label: "Applied This Month",
              subtitle: "Monthly submissions",
              value: summary.appliedThisMonth,
            }),
            _jsx(KpiCard, {
              accent: "purple",
              badge: `${summary.total.toLocaleString()} jobs`,
              label: "Average ATS Score",
              subtitle: "Across numeric scores",
              value: summary.averageAts === null ? "—" : `${summary.averageAts}%`,
            }),
          ],
        }),
        _jsxs("section", {
          className: "kpi-grid-4",
          "aria-label": "Application status counts",
          children: [
            _jsx(KpiCard, {
              accent: "emerald",
              badge: `${appliedPercent}% of total`,
              filter: "Applied",
              label: "# Applied",
              subtitle: "Submitted and confirmed",
              value: summary.applied,
            }),
            _jsx(KpiCard, {
              accent: "amber",
              badge: `${pendingPercent}% of total`,
              filter: "Pending",
              label: "# Pending",
              subtitle: "Manual applications + drafts",
              value: summary.pending,
            }),
            _jsx(KpiCard, {
              accent: "red",
              badge: `${errorPercent}% of total`,
              filter: "Error",
              label: "# Error",
              subtitle: "Error, stuck, or blocked",
              value: summary.errors,
            }),
            _jsx(KpiCard, {
              accent: "slate",
              badge: `${excludedPercent}% of total`,
              filter: "Excluded",
              label: "# Excluded",
              subtitle: "Filtered by fit or rules",
              value: summary.excluded,
            }),
          ],
        }),
        _jsxs("section", {
          className: "charts-grid",
          "aria-label": "Application analytics",
          children: [
            _jsx(DailyVelocity, { data: data.dailyVelocity }),
            _jsx(StatusDonut, { data: data.statusMix, total: summary.total }),
            _jsx(FitBreakdown, { data: data.fitTiers }),
          ],
        }),
        _jsx(RecentJobs, { rows: data.recent, statuses: data.statuses }),
        error
          ? _jsxs("div", {
              className: "inline-warning",
              role: "status",
              children: [error, " \u00B7 Showing the last loaded data."],
            })
          : null,
      ],
    })
  );
}
