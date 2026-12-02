import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useSearchParams } from "react-router-dom";
import { getApplications, updateStatus } from "../api";
import { ErrorState, LoadingState } from "../components/LoadingState";
import { PageHeading } from "../components/PageHeading";
import { ScoreBadge, StatusBadge } from "../components/StatusBadge";
import { findRowHeader, formatDate, isResumeHeader, isUrlHeader, normalizeHeader, resumeUrl, textValue, } from "../utils";
const FILTERS = ["ALL", "Applied", "Pending","Stuck","Invalid URL", "Error", "Excluded", "Other","Apply" +
" Manually","Draft Local","Draft Saved"];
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
    return (_jsxs("div", { className: "status-menu", children: [_jsxs("button", { "aria-controls": menuId, "aria-expanded": open, "aria-haspopup": "true", "aria-label": `Change status for ${jobLabel}. Current status: ${value || "Unspecified"}`, className: "status-trigger", disabled: busy, onClick: () => {
                    pinnedOpen.current = true;
                    cancelClose();
                    setOpen(true);
                }, onMouseEnter: () => {
                    cancelClose();
                    setOpen(true);
                }, onMouseLeave: () => {
                    if (!pinnedOpen.current)
                        scheduleClose();
                }, ref: triggerRef, type: "button", children: [_jsx(StatusBadge, { value: value }), _jsx("span", { "aria-hidden": "true", className: "status-trigger-caret", children: "\u25BE" })] }), open && position ? createPortal(_jsx("div", { "aria-label": `Available statuses for ${jobLabel}`, className: "status-menu-popover", id: menuId, onMouseEnter: cancelClose, onMouseLeave: () => {
                    if (!pinnedOpen.current)
                        scheduleClose();
                }, ref: menuRef, role: "group", style: { top: position.top, left: position.left }, children: statuses.map((status) => (_jsx("button", { "aria-current": status === value ? "true" : undefined, className: "status-option", disabled: busy, onClick: () => {
                        pinnedOpen.current = false;
                        cancelClose();
                        onChange(status);
                        setOpen(false);
                        triggerRef.current?.focus();
                    }, type: "button", children: status }, status))) }), document.body) : null] }));
}
function ApplicationCell({ row, header, statuses, busy, onStatusChange, }) {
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
            return (_jsx("td", { children: _jsx("a", { className: "plain-text-link", href: href, rel: "noopener noreferrer", target: "_blank", children: textValue(value) === "—" ? href : textValue(value) }) }));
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
function ApplicationTable({ data, sort, direction, busyId, columnWidths, onColumnResize, onSort, onStatusChange, }) {
    const tableWidth = Math.max(1450, 48 + data.headers.reduce((total, header) => total + (columnWidths[header] ?? defaultColumnWidth(header)), 0));
    return (_jsx("div", { className: "all-data-table-wrap", children: _jsxs("table", { className: "feed-table all-data-table", style: { width: tableWidth }, children: [_jsxs("colgroup", { children: [_jsx("col", { style: { width: 48 } }), data.headers.map((header) => (_jsx("col", { style: { width: columnWidths[header] ?? defaultColumnWidth(header) } }, header)))] }), _jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { className: "row-number-heading", children: "#" }), data.headers.map((header) => (_jsxs("th", { "aria-sort": sort === header
                                    ? direction === "asc" ? "ascending" : "descending"
                                    : "none", children: [_jsx("div", { className: "column-heading-content", children: _jsx(SortButton, { active: sort === header, direction: direction, header: header, onClick: () => onSort(header) }) }), _jsx(ColumnResizeHandle, { header: header, onResize: (width) => onColumnResize(header, width), width: columnWidths[header] ?? defaultColumnWidth(header) })] }, header)))] }) }), _jsxs("tbody", { children: [data.rows.map((row) => (_jsxs("tr", { "aria-busy": busyId === row.id, children: [_jsx("td", { className: "row-number", children: row.excel_row - 1 }), data.headers.map((header) => (_jsx(ApplicationCell, { busy: busyId === row.id, header: header, onStatusChange: onStatusChange, row: row, statuses: data.statuses }, header)))] }, row.id))), !data.rows.length ? (_jsx("tr", { children: _jsx("td", { className: "empty-table", colSpan: data.headers.length + 1, children: "No applications match the current search and filters." }) })) : null] })] }) }));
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
        const timer = window.setTimeout(() => {
            setSearch(searchInput.trim());
            setPage(1);
        }, 250);
        return () => window.clearTimeout(timer);
    }, [searchInput]);
    useEffect(() => {
        let active = true;
        getApplications({ search, filter, page, pageSize, sort, direction })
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
    }, [search, filter, page, pageSize, sort, direction, reload]);
    const firstRow = data?.total ? (data.page - 1) * data.pageSize + 1 : 0;
    const lastRow = data ? Math.min(data.page * data.pageSize, data.total) : 0;
    const rowCountLabel = data?.total
        ? `${firstRow.toLocaleString()}–${lastRow.toLocaleString()} of ${data.total.toLocaleString()}`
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
            setNotice(`Status saved to applications.xlsm as “${status}”.`);
            setReload((value) => value + 1);
        }
        catch (reason) {
            setError(reason instanceof Error ? reason.message : "Could not update this application's status.");
            setReload((value) => value + 1);
        }
        finally {
            setBusyId(null);
        }
    };
    if (!data && error) {
        return _jsx(ErrorState, { message: error, onRetry: () => setReload((value) => value + 1) });
    }
    if (!data)
        return _jsx(LoadingState, { label: "Reading applications.xlsm\u2026" });
    const statusHeader = data.headers.find((header) => isStatusHeader(header));
    return (_jsxs("main", { className: "applications-main", children: [_jsx(PageHeading, { actions: _jsx(Link, { className: "button button-secondary", to: "/overview", children: "\u2190 Back to overview" }), description: "Search, filter, open job links, and update a job's status in the source workbook.", eyebrow: "APPLICATION TRACKER", title: "All applications" }), _jsxs("section", { className: "interactive-card table-card", children: [_jsxs("div", { className: "table-toolbar applications-toolbar", children: [_jsxs("div", { className: "table-toolbar-heading", children: [_jsxs("div", { className: "live-indicator", children: [_jsx("span", { className: "live-dot" }), "SOURCE: DATA/APPLICATIONS.XLSM"] }), _jsx("span", { className: "row-count", children: rowCountLabel })] }), _jsx("div", { className: "filter-pills", role: "group", "aria-label": "Filter applications by status", children: FILTERS.map((item) => (_jsx("button", { className: `filter-btn${filter.toLowerCase() === item.toLowerCase() ? " active" : ""}`, onClick: () => updateFilter(item), type: "button", children: item === "ALL" ? "All" : item }, item))) })] }), notice ? _jsx("div", { className: "success-banner", role: "status", children: notice }) : null, error ? _jsx("div", { className: "inline-warning", role: "alert", children: error }) : null, !statusHeader ? (_jsx("div", { className: "inline-warning", role: "status", children: "This workbook is missing a Status column; status editing is unavailable." })) : null, _jsx(ApplicationTable, { busyId: busyId, columnWidths: columnWidths, data: data, direction: direction, onColumnResize: (header, width) => {
                            setColumnWidths((current) => ({ ...current, [header]: width }));
                        }, onSort: handleSort, onStatusChange: handleStatusChange, sort: sort }), _jsxs("div", { className: "pagination-bar", children: [_jsxs("span", { children: ["Page ", data.page, " of ", Math.max(data.totalPages, 1), " \u00B7 ", data.total.toLocaleString(), " applications"] }), _jsxs("div", { className: "pagination-actions", children: [_jsx("button", { className: "button button-secondary", disabled: data.page <= 1, onClick: () => setPage((current) => Math.max(1, current - 1)), type: "button", children: "Previous" }), _jsx("button", { className: "button button-secondary", disabled: !data.totalPages || data.page >= data.totalPages, onClick: () => setPage((current) => current + 1), type: "button", children: "Next" })] })] })] }), _jsx("p", { className: "table-note", children: "Showing 50 applications per page. Drag a column edge or focus it and use the arrow keys to resize. Hover or click a colored status badge to choose a new value. Close Excel before changing statuses." })] }));
}
