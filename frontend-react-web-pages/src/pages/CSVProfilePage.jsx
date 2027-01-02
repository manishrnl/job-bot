import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useSearchParams } from "react-router-dom";
import { deleteCSVRow, getCSVApplications, invalidateCSVApplicationCache } from "../api";
import { ErrorState, LoadingState } from "../components/LoadingState";
import { PageHeading } from "../components/PageHeading";
import { ScoreBadge, StatusBadge } from "../components/StatusBadge";
import { findRowHeader, formatDate, isResumeHeader, isUrlHeader, normalizeHeader, resumeUrl, textValue, } from "../utils";


const COLUMN_WIDTHS_STORAGE_KEY = "jobbot-dashboard-application-column-widths";
const MIN_COLUMN_WIDTH = 80;
const MAX_COLUMN_WIDTH = 800;

function storedColumnWidths() {
    const stored = window.localStorage.getItem(COLUMN_WIDTHS_STORAGE_KEY);
    if (!stored)
        return {};
    try {
        const parsed = JSON.parse(stored);
        if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed))
            return {};
        return Object.fromEntries(Object.entries(parsed).filter(([, width]) => typeof width === "number" &&
            Number.isFinite(width) &&
            width >= MIN_COLUMN_WIDTH &&
            width <= MAX_COLUMN_WIDTH));
    }
    catch (error) {
        if (error instanceof SyntaxError)
            return {};
        throw error;
    }
}
function isStatusHeader(header) {
    return ["status", "application status"].includes(normalizeHeader(header));
}
function isScoreHeader(header) {
    const normalized = normalizeHeader(header);
    if (["ats score", "score"].includes(normalized))
        return "ats";
    if (["fit", "fit score"].includes(normalized))
        return "fit";
    return null;
}
function isDateHeader(header) {
    return ["date", "when", "applied date"].includes(normalizeHeader(header));
}
function isNumberHeader(header) {
    return ["no", "number", "sl", "serial", "serial no", "serial number"]
        .includes(normalizeHeader(header));
}
function defaultColumnWidth(header) {
    const normalized = normalizeHeader(header);
    if (isUrlHeader(header) || isResumeHeader(header))
        return 300;
    if (["note", "notes", "reason"].includes(normalized))
        return 280;
    if (["job title", "title", "position", "company", "employer"].includes(normalized))
        return 210;
    if (isStatusHeader(header))
        return 190;
    if (isDateHeader(header))
        return 165;
    if (normalized.includes("duplicate"))
        return 140;
    return 135;
}
function ColumnResizeHandle({ header, width, onResize, }) {
    const dragStart = useRef(null);
    const handlePointerDown = (event) => {
        if (event.button !== 0)
            return;
        event.preventDefault();
        dragStart.current = { x: event.clientX, width };
        event.currentTarget.setPointerCapture(event.pointerId);
    };
    const handlePointerMove = (event) => {
        if (!dragStart.current)
            return;
        const nextWidth = dragStart.current.width + event.clientX - dragStart.current.x;
        onResize(Math.min(MAX_COLUMN_WIDTH, Math.max(MIN_COLUMN_WIDTH, Math.round(nextWidth))));
    };
    const handleKeyDown = (event) => {
        if (event.key !== "ArrowLeft" && event.key !== "ArrowRight")
            return;
        event.preventDefault();
        const delta = event.key === "ArrowRight" ? 16 : -16;
        onResize(Math.min(MAX_COLUMN_WIDTH, Math.max(MIN_COLUMN_WIDTH, width + delta)));
    };
    return (_jsx("div", { "aria-label": `Resize ${header} column`, "aria-orientation": "vertical", "aria-valuemax": MAX_COLUMN_WIDTH, "aria-valuemin": MIN_COLUMN_WIDTH, "aria-valuenow": width, className: "column-resizer", onKeyDown: handleKeyDown, onPointerCancel: () => { dragStart.current = null; }, onPointerDown: handlePointerDown, onPointerMove: handlePointerMove, onPointerUp: () => { dragStart.current = null; }, role: "separator", tabIndex: 0, title: `Drag to resize ${header}` }));
}
function SortButton({ header, active, direction, onClick, }) {
    return (_jsxs("button", { className: "sort-button", onClick: onClick, type: "button", children: [header, _jsx("span", { "aria-hidden": "true", children: active ? (direction === "asc" ? " ↑" : " ↓") : " ↕" })] }));
}
function StatusPicker({ value, statuses, busy, jobLabel, onChange, rowNumber, }) {
    const [open, setOpen] = useState(false);
    const [position, setPosition] = useState(null);
    const triggerRef = useRef(null);
    const menuRef = useRef(null);
    const closeTimer = useRef(null);
    const pinnedOpen = useRef(false);
    const menuId = `status-options-${rowNumber}`;
    const cancelClose = () => {
        if (closeTimer.current !== null) {
            window.clearTimeout(closeTimer.current);
            closeTimer.current = null;
        }
    };
    const scheduleClose = () => {
        if (pinnedOpen.current)
            return;
        cancelClose();
        closeTimer.current = window.setTimeout(() => setOpen(false), 350);
    };
    useEffect(() => {
        if (!open) {
            cancelClose();
            setPosition(null);
            return;
        }
        const placeMenu = () => {
            const rect = triggerRef.current?.getBoundingClientRect();
            if (!rect)
                return;
            const menuHeight = Math.min(260, window.innerHeight - 16);
            const top = rect.bottom + menuHeight + 8 <= window.innerHeight
                ? rect.bottom + 4
                : Math.max(8, rect.top - menuHeight - 4);
            const left = Math.min(Math.max(8, rect.left), window.innerWidth - 190);
            setPosition({ top, left });
        };
        const closeIfOutside = (event) => {
            const target = event.target;
            if (target instanceof Node &&
                !triggerRef.current?.contains(target) &&
                !menuRef.current?.contains(target)) {
                pinnedOpen.current = false;
                setOpen(false);
            }
        };
        const closeOnEscape = (event) => {
            if (event.key === "Escape") {
                pinnedOpen.current = false;
                setOpen(false);
                triggerRef.current?.focus();
            }
        };
        placeMenu();
        document.addEventListener("pointerdown", closeIfOutside);
        document.addEventListener("keydown", closeOnEscape);
        window.addEventListener("resize", placeMenu);
        window.addEventListener("scroll", placeMenu, true);
        return () => {
            document.removeEventListener("pointerdown", closeIfOutside);
            document.removeEventListener("keydown", closeOnEscape);
            window.removeEventListener("resize", placeMenu);
            window.removeEventListener("scroll", placeMenu, true);
        };
    }, [open]);
    useEffect(() => () => cancelClose(), []);
    return (_jsxs("div", {
        className: "status-menu", children: [_jsxs("button", {
            "aria-controls": menuId, "aria-expanded": open, "aria-haspopup": "true", "aria-label": `Change status for ${jobLabel}. Current status: ${value || "Unspecified"}`, className: "status-trigger", disabled: busy, onClick: () => {
                pinnedOpen.current = true;
                cancelClose();
                setOpen(true);
            }, onMouseEnter: () => {
                cancelClose();
                setOpen(true);
            }, onMouseLeave: () => {
                if (!pinnedOpen.current)
                    scheduleClose();
            }, ref: triggerRef, type: "button", children: [_jsx(StatusBadge, { value: value }), _jsx("span", { "aria-hidden": "true", className: "status-trigger-caret", children: "\u25BE" })]
        }), open && position ? createPortal(_jsx("div", {
            "aria-label": `Available statuses for ${jobLabel}`, className: "status-menu-popover", id: menuId, onMouseEnter: cancelClose, onMouseLeave: () => {
                if (!pinnedOpen.current)
                    scheduleClose();
            }, ref: menuRef, role: "group", style: { top: position.top, left: position.left }, children: statuses.map((status) => (_jsx("button", {
                "aria-current": status === value ? "true" : undefined, className: "status-option", disabled: busy, onClick: () => {
                    pinnedOpen.current = false;
                    cancelClose();
                    onChange(status);
                    setOpen(false);
                    triggerRef.current?.focus();
                }, type: "button", children: status
            }, status)))
        }), document.body) : null]
    }));
}
function ApplicationCell({ row, header, statuses, busy, onStatusChange, onCopyResumePath, readOnly = false, }) {
    const value = row.values[header];
    if (isStatusHeader(header)) {
        if (readOnly) {
            return _jsx("td", { className: "status-edit-cell", children: _jsx(StatusBadge, { value: String(value ?? "") }) });
        }
        const current = String(value ?? "");
        const titleHeader = findRowHeader(row, ["job title", "title", "position"]);
        const jobLabel = String(titleHeader ? row.values[titleHeader] ?? "job" : "job");
        return (_jsx("td", { className: "status-edit-cell", children: _jsx(StatusPicker, { busy: busy, jobLabel: jobLabel, onChange: (status) => onStatusChange(row, status), rowNumber: row.excel_row, statuses: statuses, value: current }) }));
    }
    if (isUrlHeader(header)) {
        const href = row.links[header];
        if (href) {
            return (_jsx("td", { children: _jsx("a", { className: "plain-text-link", href: href, onClick: () => { void onCopyResumePath(row); }, rel: "noopener noreferrer", target: "_blank", title: readOnly ? "Open job and copy link" : "Open LinkedIn job and copy resume path", children: textValue(value) === "—" ? href : textValue(value) }) }));
        }
    }
    if (isResumeHeader(header) && String(value ?? "").toLowerCase().endsWith(".pdf")) {
        return (_jsx("td", { children: _jsx("a", { className: "plain-text-link", href: resumeUrl(row), rel: "noopener noreferrer", target: "_blank", children: String(value) }) }));
    }
    const scoreKind = isScoreHeader(header);
    if (scoreKind) {
        return _jsx("td", { children: _jsx(ScoreBadge, { kind: scoreKind, value: value }) });
    }
    if (isDateHeader(header)) {
        return _jsx("td", { className: "date-cell", children: formatDate(value) });
    }
    if (normalizeHeader(header).startsWith("duplicate")) {
        const duplicate = String(value ?? "") === "Duplicate";
        return (_jsx("td", { children: _jsx("span", { className: `duplicate-badge ${duplicate ? "is-duplicate" : "is-unique"}`, children: textValue(value) }) }));
    }
    const isNote = ["note", "notes", "reason"].includes(normalizeHeader(header));
    return (_jsx("td", { className: isNote ? "note-cell" : "", title: String(value ?? ""), children: textValue(value) }));
}
function ApplicationTable({ data, sort, direction, busyId, columnWidths, onColumnResize, onSort, onStatusChange, onCopyResumePath, onDelete, readOnly = false, }) {
    const tableWidth = Math.max(1450, 96 + data.headers.reduce((total, header) => total + (columnWidths[header] ?? defaultColumnWidth(header)), 0));
    const statuses = data.statuses.filter((status) => status.toLowerCase() !== "all");
    return (
        <div className="all-data-table-wrap">
            <table className="feed-table all-data-table" style={{ width: tableWidth }}>
                <colgroup>
                    <col style={{ width: 48 }} />
                    <col style={{ width: 48 }} />
                    {data.headers.map((header) => (
                        <col key={header} style={{ width: columnWidths[header] ?? defaultColumnWidth(header) }} />
                    ))}
                </colgroup>
                <thead>
                    <tr>
                        <th className="row-number-heading">#</th>
                        <th className="row-actions-heading">Actions</th>
                        {data.headers.map((header) => (
                            <th
                                key={header}
                                aria-sort={
                                    sort === header
                                        ? direction === "asc" ? "ascending" : "descending"
                                        : "none"
                                }
                            >
                                <div className="column-heading-content">
                                    <SortButton
                                        active={sort === header}
                                        direction={direction}
                                        header={header}
                                        onClick={() => onSort(header)}
                                    />
                                </div>
                                <ColumnResizeHandle
                                    header={header}
                                    onResize={(width) => onColumnResize(header, width)}
                                    width={columnWidths[header] ?? defaultColumnWidth(header)}
                                />
                            </th>
                        ))}
                    </tr>
                </thead>
                <tbody>
                    {data.rows.map((row) => (
                        <tr key={row.id} aria-busy={busyId === row.id}>
                            <td className="row-number">{row.excel_row - 1}</td>
                            <td className="row-actions">
                                <button
                                    aria-label="Delete this CSV job"
                                    className="delete-row-button"
                                    disabled={busyId === row.id}
                                    onClick={() => onDelete(row)}
                                    title="Delete this row from Jobs.csv"
                                    type="button"
                                >
                                    <img
                                        alt=""
                                        aria-hidden="true"
                                        className="delete-row-icon"
                                        src="/assets/delete.png"
                                    />
                                </button>
                            </td>
                            {data.headers.map((header) => (
                                <ApplicationCell
                                    key={header}
                                    busy={busyId === row.id}
                                    header={header}
                                    onCopyResumePath={onCopyResumePath}
                                    onStatusChange={onStatusChange}
                                    row={row}
                                    statuses={statuses}
                                    readOnly={readOnly}
                                />
                            ))}
                        </tr>
                    ))}
                    {!data.rows.length ? (
                        <tr>
                            <td className="empty-table" colSpan={data.headers.length + 2}>
                                No applications match the current search and filters.
                            </td>
                        </tr>
                    ) : null}
                </tbody>
            </table>
        </div>
    );
}
function CSVProfilePage() {
    const pageSize = 50;
    const [searchParams, setSearchParams] = useSearchParams();
    const initialFilter = searchParams.get("filter") ?? "ALL";
    const [filter, setFilter] = useState(initialFilter);
    const [searchInput, setSearchInput] = useState(searchParams.get("search") ?? "");
    const [search, setSearch] = useState(searchInput);
    const [page, setPage] = useState(1);
    const [sort, setSort] = useState("");
    const [direction, setDirection] = useState("asc");
    const [columnWidths, setColumnWidths] = useState(storedColumnWidths);
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [notice, setNotice] = useState("");
    const [busyId, setBusyId] = useState(null);
    const [reload, setReload] = useState(0);
    const [deleteTarget, setDeleteTarget] = useState(null);
    useEffect(() => {
        const queryFilter = searchParams.get("filter") ?? "ALL";
        const querySearch = searchParams.get("search") ?? "";
        setFilter(queryFilter);
        setSearchInput(querySearch);
    }, [searchParams]);
    useEffect(() => {
        window.localStorage.setItem(COLUMN_WIDTHS_STORAGE_KEY, JSON.stringify(columnWidths));
    }, [columnWidths]);
    useEffect(() => {
        if (!deleteTarget)
            return;
        const handleEscape = (event) => {
            if (event.key === "Escape" && busyId !== deleteTarget.row.id)
                setDeleteTarget(null);
        };
        document.addEventListener("keydown", handleEscape);
        return () => document.removeEventListener("keydown", handleEscape);
    }, [deleteTarget, busyId]);
    useEffect(() => {
        if (!notice)
            return;
        const timer = window.setTimeout(() => setNotice(""), 5000);
        return () => window.clearTimeout(timer);
    }, [notice]);
    useEffect(() => {
        const timer = window.setTimeout(() => {
            setSearch(searchInput.trim());
            setPage(1);
        }, 250);
        return () => window.clearTimeout(timer);
    }, [searchInput]);
    useEffect(() => {
        let active = true;
        getCSVApplications(reload > 0)
            .then((result) => {
                if (active) {
                    setData(result);
                    setError("");
                }
            })
            .catch((reason) => {
                if (active)
                    setError(reason instanceof Error ? reason.message : "Could not load jobs.csv.");
            });
        return () => {
            active = false;
        };
    }, [reload]);
    const viewData = useMemo(() => {
        if (!data) return null;
        let rows = [...data.rows];
        const visibleHeaders = data.headers.filter((header) => !isNumberHeader(header));
        const query = search.trim().toLowerCase();
        if (query) {
            rows = rows.filter((row) => Object.values(row.values)
                .some((value) => String(value ?? "").toLowerCase().includes(query)));
        }
        const statusHeader = visibleHeaders.find((header) => isStatusHeader(header));
        if (filter !== "ALL" && statusHeader) {
            const wanted = filter.toLowerCase();
            rows = rows.filter((row) => String(row.values[statusHeader] ?? "").trim().toLowerCase() === wanted);
        }
        const header = data.headers.find((item) => item.toLowerCase() === sort.toLowerCase());
        if (header) {
            rows.sort((left, right) => {
                const a = String(left.values[header] ?? "").toLowerCase();
                const b = String(right.values[header] ?? "").toLowerCase();
                const compared = a.localeCompare(b, undefined, { numeric: true });
                return direction === "asc" ? compared : -compared;
            });
        }
        const total = rows.length;
        const totalPages = Math.max(1, Math.ceil(total / pageSize));
        const safePage = Math.min(Math.max(page, 1), totalPages);
        const start = (safePage - 1) * pageSize;
        return {
            ...data,
            headers: visibleHeaders,
            rows: rows.slice(start, start + pageSize),
            total,
            page: safePage,
            pageSize,
            totalPages,
        };
    }, [data, search, filter, page, pageSize, sort, direction]);
    const firstRow = viewData?.total ? (viewData.page - 1) * viewData.pageSize + 1 : 0;
    const lastRow = viewData ? Math.min(viewData.page * viewData.pageSize, viewData.total) : 0;
    const rowCountLabel = viewData?.total
        ? `${firstRow.toLocaleString()}–${lastRow.toLocaleString()} of ${viewData.total.toLocaleString()}`
        : "0 applications";
    const updateFilter = (value) => {
        setFilter(value);
        setPage(1);
        const next = new URLSearchParams(searchParams);
        if (value === "ALL")
            next.delete("filter");
        else
            next.set("filter", value);
        setSearchParams(next);
    };
    const handleSort = (header) => {
        if (sort === header) {
            setDirection((current) => current === "asc" ? "desc" : "asc");
        }
        else {
            setSort(header);
            setDirection(header === "Date" ? "desc" : "asc");
        }
        setPage(1);
    };
    const handleCopyJobLink = async (row) => {
        const linkHeader = data?.headers.find((header) => isUrlHeader(header));
        const jobLink = linkHeader ? String(row.values[linkHeader] ?? "").trim() : "";
        if (!jobLink || jobLink === "—") {
            setNotice("");
            setError("No job link is available for this row.");
            return;
        }
        try {
            await navigator.clipboard.writeText(jobLink);
            setError("");
            setNotice("Copied job link to clipboard.");
        }
        catch {
            setNotice("");
            setError("Could not copy the job link. Check browser clipboard permissions.");
        }
    };
    if (!data && error) {
        return _jsx(ErrorState, {
            message: error, onRetry: () => {
                invalidateCSVApplicationCache();
                setReload((value) => value + 1);
            }
        });
    }
    if (!data)
        return _jsx(LoadingState, { label: "Reading data/Jobs.csv\u2026" });
    const statusHeader = data.headers.find((header) => isStatusHeader(header));

    const refreshJobs = async () => {
        setBusyId("refresh-csv");
        setNotice("Refreshing jobs from CSV...");
        setError("");

        try {
            invalidateCSVApplicationCache();
            const result = await getCSVApplications(true);
            setData(result);
            setNotice("Jobs refreshed from data/Jobs.csv.");
        } catch (reason) {
            setNotice("");
            setError(
                reason instanceof Error
                    ? reason.message
                    : "Could not refresh jobs from CSV."
            );
        } finally {
            setBusyId(null);
        }
    };

    const handleDeleteRow = async (row) => {
        const titleHeader = findRowHeader(row, ["job title", "title", "role", "position"]);
        const companyHeader = findRowHeader(row, ["company", "employer"]);
        const urlHeader = findRowHeader(row, ["job url", "job link", "link", "url"]);
        const descriptionHeader = findRowHeader(row, [
            "job description",
            "description",
            "jd",
            "details",
        ]);
        const jobLabel = titleHeader
            ? String(row.values[titleHeader] ?? "this job").trim()
            : "this job";
        setDeleteTarget({
            row,
            jobLabel,
            company: companyHeader ? String(row.values[companyHeader] ?? "").trim() : "",
            url: urlHeader ? String(row.values[urlHeader] ?? "").trim() : "",
            description: descriptionHeader ? String(row.values[descriptionHeader] ?? "").trim() : "",
            csvRow: row.excel_row ?? null,
        });
    };

    const confirmDeleteRow = async () => {
        if (!deleteTarget)
            return;
        const { row, jobLabel } = deleteTarget;
        setBusyId(row.id);
        setNotice("");
        setError("");
        try {
            await deleteCSVRow(row.id, data.version);
            invalidateCSVApplicationCache();
            const result = await getCSVApplications(true);
            setData(result);
            setPage((current) => Math.max(1, Math.min(current, Math.max(1, Math.ceil((result.total - 1) / pageSize)))));
            setNotice(`Deleted "${jobLabel}" (${deleteTarget.URL}) from data/Jobs.csv.`);
            setDeleteTarget(null);
        } catch (reason) {
            invalidateCSVApplicationCache();
            setError(reason instanceof Error ? reason.message : "Could not delete this CSV row.");
        } finally {
            setBusyId(null);
        }
    };

    return (
        <main className="applications-main">
            <PageHeading
                actions={<Link className="button button-secondary" to="/overview">← Back to overview</Link>}
                description="Search, filter, sort, and open job links from the jobs CSV."
                eyebrow="APPLICATION TRACKER"
                title="CSV applications"
            />
            <section className="interactive-card table-card">
                <div className="table-toolbar applications-toolbar">
                    <div className="table-toolbar-heading">
                        <div className="live-indicator">
                            <span className="live-dot" />
                            🗃️ SOURCE: data/Jobs.csv
                        </div>
                        <div className="applications-toolbar-meta">
                            <span className="row-count">{rowCountLabel}</span>
                            <button
                                aria-label="Refresh jobs"
                                className="button button-secondary"
                                disabled={busyId === "refresh-csv"}
                                onClick={refreshJobs}
                                title="Refresh jobs from the backend"
                                type="button"
                            >
                                {busyId === "refresh-csv" ? "↻ Refreshing..." : "↻ Refresh"}
                            </button>
                        </div>
                    </div>
                    <div className="filter-pills" role="group" aria-label="Filter applications by status">
                        {["ALL", ...data.statuses.filter((item) => item.toLowerCase() !== "all")].map((item) => (
                            <button
                                key={item}
                                className={`filter-btn${filter.toLowerCase() === item.toLowerCase() ? " active" : ""}`}
                                onClick={() => updateFilter(item)}
                                type="button"
                            >
                                {item === "ALL" ? "All" : item}
                            </button>
                        ))}
                    </div>
                </div>
                {notice ? (
                    <div className="success-banner" role="status">
                        <span>{notice}</span>
                    </div>
                ) : null}
                {error ? <div className="inline-error" role="alert">{error}</div> : null}
                {!statusHeader ? (
                    <div className="inline-warning" role="status">
                        This CSV is missing a Status column; status filtering is unavailable.
                    </div>
                ) : null}
                <ApplicationTable
                    busyId={busyId}
                    columnWidths={columnWidths}
                    data={viewData ?? data}
                    direction={direction}
                    onCopyResumePath={handleCopyJobLink}
                    onColumnResize={(header, width) => {
                        setColumnWidths((current) => ({ ...current, [header]: width }));
                    }}
                    onDelete={handleDeleteRow}
                    onSort={handleSort}
                    onStatusChange={() => { }}
                    sort={sort}
                    readOnly={true}
                />
                <div className="pagination-bar">
                    <span>
                        Page {viewData?.page ?? 1} of {Math.max(viewData?.totalPages ?? 1, 1)} · {(viewData?.total ?? 0).toLocaleString()} applications
                    </span>
                    <div className="pagination-actions">
                        <button
                            className="button button-secondary"
                            disabled={(viewData?.page ?? 1) <= 1}
                            onClick={() => setPage((current) => Math.max(1, current - 1))}
                            type="button"
                        >
                            Previous
                        </button>
                        <button
                            className="button button-secondary"
                            disabled={!viewData?.totalPages || (viewData?.page ?? 1) >= viewData.totalPages}
                            onClick={() => setPage((current) => current + 1)}
                            type="button"
                        >
                            Next
                        </button>
                    </div>
                </div>
            </section>
            <p className="table-note">
                Showing 50 applications per page. Drag a column edge or focus it and use the arrow keys to resize.
                This CSV view is read-only.
            </p>
            {deleteTarget ? createPortal(
                <div
                    aria-labelledby="delete-csv-title"
                    aria-modal="true"
                    className="delete-modal-overlay"
                    onMouseDown={(event) => {
                        if (event.target === event.currentTarget && busyId !== deleteTarget.row.id)
                            setDeleteTarget(null);
                    }}
                    role="dialog"
                >




                    <div className="delete-modal-card">
                        <button
                            aria-label="Close delete dialog"
                            className="delete-modal-close"
                            disabled={busyId === deleteTarget.row.id}
                            onClick={() => setDeleteTarget(null)}
                            type="button"
                        >
                            ×
                        </button>
                        <div className="delete-modal-icon" aria-hidden="true">!</div>
                        <div className="delete-modal-content">
                            <span className="delete-modal-eyebrow">PERMANENT ACTION</span>
                            <h2 id="delete-csv-title">Delete this job?</h2>
                            <div className="delete-job-summary">
                                <div>
                                    <span>Job title</span>
                                    <strong>{deleteTarget.jobLabel}</strong>
                                </div>
                                {deleteTarget.company ? (
                                    <div>
                                        <span>Company</span>
                                        <strong>{deleteTarget.company}</strong>
                                    </div>
                                ) : null}
                                {deleteTarget.url ? (
                                    <div className="delete-job-url">
                                        <span>Job URL</span>
                                        <a href={deleteTarget.url} rel="noopener noreferrer" target="_blank">
                                            {deleteTarget.url}
                                        </a>
                                    </div>
                                ) : null}
                                <div>
                                    <span>CSV location</span>
                                    <strong>
                                        Row {deleteTarget.csvRow - 1}
                                      
                                    </strong>
                                </div>
                                {deleteTarget.description ? (
                                    <div className="delete-job-description">
                                        <span>Job description</span>
                                        <p>{deleteTarget.description}</p>
                                    </div>
                                ) : null}
                            </div>
                            <p className="delete-modal-warning">
                                This row will be removed from <code>data/Jobs.csv</code> and cannot be undone.
                            </p>
                        </div>
                        <div className="delete-modal-actions">
                            <button
                                className="button button-secondary"
                                disabled={busyId === deleteTarget.row.id}
                                onClick={() => setDeleteTarget(null)}
                                type="button"
                            >
                                Cancel
                            </button>
                            <button
                                className="delete-modal-confirm"
                                disabled={busyId === deleteTarget.row.id}
                                onClick={() => void confirmDeleteRow()}
                                type="button"
                            >
                                {busyId === deleteTarget.row.id ? "Deleting..." : "Delete Job"}
                            </button>
                        </div>
                    </div>










                </div>,
                document.body
            ) : null}
        </main>
    );
}

export default CSVProfilePage;