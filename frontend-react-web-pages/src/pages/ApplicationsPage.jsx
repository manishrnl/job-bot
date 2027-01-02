import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useSearchParams } from "react-router-dom";
import { getAllApplications, getApplicationsVersion, invalidateApplicationCaches, updateStatus } from "../api";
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
function statusMatchesFilter(status, filter) {
    const current = String(status ?? "").trim().toLowerCase();
    const selected = String(filter ?? "ALL").trim().toLowerCase();
    if (selected === "all") return true;
    if (selected === "pending") return ["apply manually", "draft"].includes(current);
    if (selected === "error") return ["error", "invalid url"].includes(current);
    if (selected === "excluded") return ["low-fit", "2+ years of exp."].includes(current);
    if (selected === "other") {
        return !["applied", "apply manually", "draft", "error", "invalid url",
            "low-fit", "2+ years of exp."].includes(current);
    }
    return current === selected;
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
function ApplicationCell({ row, header, statuses, busy, onStatusChange, onCopyResumePath, }) {
    const value = row.values[header];
    if (isStatusHeader(header)) {
        const current = String(value ?? "");
        const titleHeader = findRowHeader(row, ["job title", "title", "position"]);
        const jobLabel = String(titleHeader ? row.values[titleHeader] ?? "job" : "job");
        return (_jsx("td", { className: "status-edit-cell", children: _jsx(StatusPicker, { busy: busy, jobLabel: jobLabel, onChange: (status) => onStatusChange(row, status), rowNumber: row.excel_row, statuses: statuses, value: current }) }));
    }
    if (isUrlHeader(header)) {
        const href = row.links[header];
        if (href) {
            return (_jsx("td", { children: _jsx("a", { className: "plain-text-link", href: href, onClick: () => { void onCopyResumePath(row); }, rel: "noopener noreferrer", target: "_blank", title: "Open LinkedIn job and copy resume path", children: textValue(value) === "—" ? href : textValue(value) }) }));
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
function ApplicationTable({ data, sort, direction, busyId, columnWidths, onColumnResize, onSort, onStatusChange, onCopyResumePath, }) {
    const tableWidth = Math.max(1450, 48 + data.headers.reduce((total, header) => total + (columnWidths[header] ?? defaultColumnWidth(header)), 0));
    const statuses = data.statuses.filter((status) => status.toLowerCase() !== "all");
    return (
        <div className="all-data-table-wrap">
            <table className="feed-table all-data-table" style={{ width: tableWidth }}>
                <colgroup>
                    <col style={{ width: 48 }} />
                    {data.headers.map((header) => (
                        <col key={header} style={{ width: columnWidths[header] ?? defaultColumnWidth(header) }} />
                    ))}
                </colgroup>
                <thead>
                    <tr>
                        <th className="row-number-heading">#</th>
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
                            {data.headers.map((header) => (
                                <ApplicationCell
                                    key={header}
                                    busy={busyId === row.id}
                                    header={header}
                                    onCopyResumePath={onCopyResumePath}
                                    onStatusChange={onStatusChange}
                                    row={row}
                                    statuses={statuses}
                                />
                            ))}
                        </tr>
                    ))}
                    {!data.rows.length ? (
                        <tr>
                            <td className="empty-table" colSpan={data.headers.length + 1}>
                                No applications match the current search and filters.
                            </td>
                        </tr>
                    ) : null}
                </tbody>
            </table>
        </div>
    );
}
export function ApplicationsPage() {
    const pageSize = 50;
    const [searchParams, setSearchParams] = useSearchParams();
    const initialFilter = searchParams.get("filter") ?? "ALL";
    const [filter, setFilter] = useState(initialFilter);
    const [searchInput, setSearchInput] = useState(searchParams.get("search") ?? "");
    const [search, setSearch] = useState(searchInput);
    const [page, setPage] = useState(1);
    const [sort, setSort] = useState("Date");
    const [direction, setDirection] = useState("desc");
    const [columnWidths, setColumnWidths] = useState(storedColumnWidths);
    const [data, setData] = useState(null);
    const [error, setError] = useState("");
    const [notice, setNotice] = useState("");
    const [busyId, setBusyId] = useState(null);
    const [reload, setReload] = useState(0);
    const [excelUpdateAvailable, setExcelUpdateAvailable] = useState(false);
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
        getAllApplications(reload > 0)
            .then((result) => {
                if (active) {
                    setData(result);
                    setError("");
                }
            })
            .catch((reason) => {
                if (active)
                    setError(reason instanceof Error ? reason.message : "Could not load applications.");
            });
        return () => {
            active = false;
        };
    }, [reload]);
    useEffect(() => {
        if (!data || busyId) return;
        let active = true;
        const checkInterval = window.setInterval(() => {
            getApplicationsVersion()
                .then((latest) => {
                    if (!active) return;
                    if (latest.version !== data.version) {
                        setExcelUpdateAvailable(true);
                        setNotice("New data was found in Excel. Click Refresh to load it.");
                    }
                })
                .catch(() => {
                    // The next polling attempt will retry without disrupting the page.
                });
        }, 10000);
        return () => {
            active = false;
            window.clearInterval(checkInterval);
        };
    }, [data, busyId]);
    const viewData = useMemo(() => {
        if (!data) return null;
        let rows = [...data.rows];
        const query = search.trim().toLowerCase();
        if (query) {
            rows = rows.filter((row) => Object.values(row.values)
                .some((value) => String(value ?? "").toLowerCase().includes(query)));
        }
        const statusHeader = data.headers.find((header) => isStatusHeader(header));
        if (filter !== "ALL" && statusHeader) {
            rows = rows.filter((row) => statusMatchesFilter(row.values[statusHeader], filter));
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
    const handleStatusChange = async (row, status) => {
        if (!data || !status)
            return;
        setBusyId(row.id);
        setNotice("");
        setError("");
        try {
            await updateStatus(row.id, status, data.version);
            invalidateApplicationCaches();
            setNotice(`Status saved to applications.xlsm as “${status}”.`);
            setReload((value) => value + 1);
        }
        catch (reason) {
            invalidateApplicationCaches();
            setError(reason instanceof Error ? reason.message : "Could not update this application's status.");
            setReload((value) => value + 1);
        }
        finally {
            setBusyId(null);
        }
    };
    const handleCopyResumePath = async (row) => {
        const resumeHeader = data?.headers.find((header) => isResumeHeader(header));
        const resumePath = resumeHeader ? String(row.values[resumeHeader] ?? "").trim() : "";
        if (!resumePath || resumePath === "—") {
            setNotice("");
            setError("No resume file path is available for this application.");
            return;
        }
        try {
            await navigator.clipboard.writeText(resumePath);
            setError("");
            setNotice("Copied resume path to clipboard.");
        }
        catch {
            setNotice("");
            setError("Could not copy the resume path. Check browser clipboard permissions.");
        }
    };
    if (!data && error) {
        return _jsx(ErrorState, {
            message: error, onRetry: () => {
                invalidateApplicationCaches();
                setReload((value) => value + 1);
            }
        });
    }
    if (!data)
        return _jsx(LoadingState, { label: "Reading applications.xlsm\u2026" });
    const statusHeader = data.headers.find((header) => isStatusHeader(header));

    const deleteNAResumeColumn = async () => {
        if (!data) return;

        setBusyId("delete-na-resume");
        setNotice("Deleting N/A Resume column from applications.xlsm...");
        setError("");

        try {
            const response = await fetch("/api/delete-na-resume-column", {
                method: "POST",
            });

            if (!response.ok) {
                const errorBody = await response.json().catch(() => null);
                throw new Error(
                    errorBody?.message || errorBody?.error || `Request failed (${response.status})`
                );
            }

            const result = await response.json().catch(() => null);
            const deleted = Number(result?.deleted);

            setNotice(
                deleted > 0
                    ? `Deleted ${deleted} N/A Resume row${deleted === 1 ? "" : "s"} from applications.xlsm.`
                    : "No N/A Resume rows were found."
            );

        } catch (reason) {
            setNotice("");
            setError(
                reason instanceof Error
                    ? reason.message
                    : "Could not delete the N/A Resume column."
            );
        } finally {
            invalidateApplicationCaches();
            setReload((value) => value + 1);
            setBusyId(null);
        }
    };

    const refreshApplications = async () => {
        setBusyId("refresh-applications");
        setExcelUpdateAvailable(false);
        setNotice("Refreshing applications from Excel...");
        setError("");

        try {
            invalidateApplicationCaches();
            const result = await getAllApplications(true);
            setData(result);
            setNotice(
                "Applications refreshed. If new Excel data is not shown, hard refresh your browser with Ctrl+Shift+R."
            );
        } catch (reason) {
            setNotice("");
            setError(
                reason instanceof Error
                    ? reason.message
                    : "Could not refresh applications from Excel."
            );
        } finally {
            setBusyId(null);
        }
    };

    return (
        <main className="applications-main">
            <PageHeading
                actions={<Link className="button button-secondary" to="/overview">← Back to overview</Link>}
                description="Search, filter, open job links, and update a job's status in the source workbook."
                eyebrow="APPLICATION TRACKER"
                title="All applications"
            />
            <section className="interactive-card table-card">
                <div className="table-toolbar applications-toolbar">
                    <div className="table-toolbar-heading">
                        <div className="live-indicator">
                            <span className="live-dot" />
                            🗃️ SOURCE: 🗄️data/applications.xlsm


                        </div>   <button
                            className="button button-secondary"
                            disabled={busyId === "delete-na-resume"}
                            onClick={deleteNAResumeColumn}
                        >
                            {busyId === "delete-na-resume" ? "Deleting..." : "♻️ Delete All N/A Resume Rows"}
                        </button>
                        <div className="applications-toolbar-meta">
                            <span className="row-count">{rowCountLabel}</span>
                            <button
                                aria-label="Refresh applications"
                                className="button button-secondary"
                                disabled={busyId === "refresh-applications"}
                                onClick={refreshApplications}
                                title="Refresh applications from the backend"
                                type="button"
                            >
                                {busyId === "refresh-applications" ? "↻ Refreshing..." : "↻ Refresh"}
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
                        {excelUpdateAvailable ? (
                            <button
                                className="button button-secondary"
                                disabled={busyId === "refresh-applications"}
                                onClick={refreshApplications}
                                type="button"
                            >
                                {busyId === "refresh-applications" ? "↻ Refreshing..." : "↻ Refresh"}
                            </button>

                        ) : null}
                    </div>
                ) : null}
                {error ? <div className="inline-error" role="alert">{error}</div> : null}
                {!statusHeader ? (
                    <div className="inline-warning" role="status">
                        This workbook is missing a Status column; status editing is unavailable.
                    </div>
                ) : null}
                <ApplicationTable
                    busyId={busyId}
                    columnWidths={columnWidths}
                    data={viewData ?? data}
                    direction={direction}
                    onCopyResumePath={handleCopyResumePath}
                    onColumnResize={(header, width) => {
                        setColumnWidths((current) => ({ ...current, [header]: width }));
                    }}
                    onSort={handleSort}
                    onStatusChange={handleStatusChange}
                    sort={sort}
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
                Hover or click a colored status badge to choose a new value. Close Excel before changing statuses.
            </p>
        </main>
    );
}
