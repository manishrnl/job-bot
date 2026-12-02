import { useEffect, useRef, useState } from "react";
import type { PointerEvent as ReactPointerEvent, KeyboardEvent as ReactKeyboardEvent } from "react";
import { createPortal } from "react-dom";
import { Link, useSearchParams } from "react-router-dom";
import { getApplications, updateStatus } from "../api";
import { ErrorState, LoadingState } from "../components/LoadingState";
import { PageHeading } from "../components/PageHeading";
import { ScoreBadge, StatusBadge } from "../components/StatusBadge";
import {
  findRowHeader,
  formatDate,
  isResumeHeader,
  isUrlHeader,
  normalizeHeader,
  resumeUrl,
  textValue,
} from "../utils";
import type { ApplicationRow, ApplicationsData } from "../types";

type StatusFilter = "ALL" | "Applied" | "Pending" | "Error" | "Excluded" | "Other";

const FILTERS: StatusFilter[] = ["ALL", "Applied", "Pending", "Error", "Excluded", "Other"];
const COLUMN_WIDTHS_STORAGE_KEY = "jobbot-dashboard-application-column-widths";
const MIN_COLUMN_WIDTH = 80;
const MAX_COLUMN_WIDTH = 800;

function storedColumnWidths(): Record<string, number> {
  const stored = window.localStorage.getItem(COLUMN_WIDTHS_STORAGE_KEY);
  if (!stored) return {};
  try {
    const parsed: unknown = JSON.parse(stored);
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) return {};
    return Object.fromEntries(
      Object.entries(parsed).filter(
        ([, width]) =>
          typeof width === "number" &&
          Number.isFinite(width) &&
          width >= MIN_COLUMN_WIDTH &&
          width <= MAX_COLUMN_WIDTH,
      ),
    );
  } catch (error) {
    if (error instanceof SyntaxError) return {};
    throw error;
  }
}

function isStatusHeader(header: string): boolean {
  return ["status", "application status"].includes(normalizeHeader(header));
}

function isScoreHeader(header: string): "ats" | "fit" | null {
  const normalized = normalizeHeader(header);
  if (["ats score", "score"].includes(normalized)) return "ats";
  if (["fit", "fit score"].includes(normalized)) return "fit";
  return null;
}

function isDateHeader(header: string): boolean {
  return ["date", "when", "applied date"].includes(normalizeHeader(header));
}

function defaultColumnWidth(header: string): number {
  const normalized = normalizeHeader(header);
  if (isUrlHeader(header) || isResumeHeader(header)) return 300;
  if (["note", "notes", "reason"].includes(normalized)) return 280;
  if (["job title", "title", "position", "company", "employer"].includes(normalized)) return 210;
  if (isStatusHeader(header)) return 190;
  if (isDateHeader(header)) return 165;
  if (normalized.includes("duplicate")) return 140;
  return 135;
}

function ColumnResizeHandle({
  header,
  width,
  onResize,
}: {
  header: string;
  width: number;
  onResize: (width: number) => void;
}) {
  const dragStart = useRef<{ x: number; width: number } | null>(null);

  const handlePointerDown = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (event.button !== 0) return;
    event.preventDefault();
    dragStart.current = { x: event.clientX, width };
    event.currentTarget.setPointerCapture(event.pointerId);
  };

  const handlePointerMove = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (!dragStart.current) return;
    const nextWidth = dragStart.current.width + event.clientX - dragStart.current.x;
    onResize(Math.min(MAX_COLUMN_WIDTH, Math.max(MIN_COLUMN_WIDTH, Math.round(nextWidth))));
  };

  const handleKeyDown = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    const delta = event.key === "ArrowRight" ? 16 : -16;
    onResize(Math.min(MAX_COLUMN_WIDTH, Math.max(MIN_COLUMN_WIDTH, width + delta)));
  };

  return (
    <div
      aria-label={`Resize ${header} column`}
      aria-orientation="vertical"
      aria-valuemax={MAX_COLUMN_WIDTH}
      aria-valuemin={MIN_COLUMN_WIDTH}
      aria-valuenow={width}
      className="column-resizer"
      onKeyDown={handleKeyDown}
      onPointerCancel={() => { dragStart.current = null; }}
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={() => { dragStart.current = null; }}
      role="separator"
      tabIndex={0}
      title={`Drag to resize ${header}`}
    />
  );
}

function SortButton({
  header,
  active,
  direction,
  onClick,
}: {
  header: string;
  active: boolean;
  direction: "asc" | "desc";
  onClick: () => void;
}) {
  return (
    <button className="sort-button" onClick={onClick} type="button">
      {header}
      <span aria-hidden="true">{active ? (direction === "asc" ? " ↑" : " ↓") : " ↕"}</span>
    </button>
  );
}

function StatusPicker({
  value,
  statuses,
  busy,
  jobLabel,
  onChange,
  rowNumber,
}: {
  value: string;
  statuses: string[];
  busy: boolean;
  jobLabel: string;
  onChange: (status: string) => void;
  rowNumber: number;
}) {
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState<{ top: number; left: number } | null>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const closeTimer = useRef<number | null>(null);
  const pinnedOpen = useRef(false);
  const menuId = `status-options-${rowNumber}`;

  const cancelClose = () => {
    if (closeTimer.current !== null) {
      window.clearTimeout(closeTimer.current);
      closeTimer.current = null;
    }
  };

  const scheduleClose = () => {
    if (pinnedOpen.current) return;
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
      if (!rect) return;
      const menuHeight = Math.min(260, window.innerHeight - 16);
      const top = rect.bottom + menuHeight + 8 <= window.innerHeight
        ? rect.bottom + 4
        : Math.max(8, rect.top - menuHeight - 4);
      const left = Math.min(Math.max(8, rect.left), window.innerWidth - 190);
      setPosition({ top, left });
    };
    const closeIfOutside = (event: PointerEvent) => {
      const target = event.target;
      if (
        target instanceof Node &&
        !triggerRef.current?.contains(target) &&
        !menuRef.current?.contains(target)
      ) {
        pinnedOpen.current = false;
        setOpen(false);
      }
    };
    const closeOnEscape = (event: KeyboardEvent) => {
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

  return (
    <div className="status-menu">
      <button
        aria-controls={menuId}
        aria-expanded={open}
        aria-haspopup="true"
        aria-label={`Change status for ${jobLabel}. Current status: ${value || "Unspecified"}`}
        className="status-trigger"
        disabled={busy}
        onClick={() => {
          pinnedOpen.current = true;
          cancelClose();
          setOpen(true);
        }}
        onMouseEnter={() => {
          cancelClose();
          setOpen(true);
        }}
        onMouseLeave={() => {
          if (!pinnedOpen.current) scheduleClose();
        }}
        ref={triggerRef}
        type="button"
      >
        <StatusBadge value={value} />
        <span aria-hidden="true" className="status-trigger-caret">▾</span>
      </button>
      {open && position ? createPortal(
        <div
          aria-label={`Available statuses for ${jobLabel}`}
          className="status-menu-popover"
          id={menuId}
          onMouseEnter={cancelClose}
          onMouseLeave={() => {
            if (!pinnedOpen.current) scheduleClose();
          }}
          ref={menuRef}
          role="group"
          style={{ top: position.top, left: position.left }}
        >
          {statuses.map((status) => (
            <button
              aria-current={status === value ? "true" : undefined}
              className="status-option"
              disabled={busy}
              key={status}
              onClick={() => {
                pinnedOpen.current = false;
                cancelClose();
                onChange(status);
                setOpen(false);
                triggerRef.current?.focus();
              }}
              type="button"
            >
              {status}
            </button>
          ))}
        </div>,
        document.body,
      ) : null}
    </div>
  );
}

function ApplicationCell({
  row,
  header,
  statuses,
  busy,
  onStatusChange,
}: {
  row: ApplicationRow;
  header: string;
  statuses: string[];
  busy: boolean;
  onStatusChange: (row: ApplicationRow, status: string) => void;
}) {
  const value = row.values[header];
  if (isStatusHeader(header)) {
    const current = String(value ?? "");
    const titleHeader = findRowHeader(row, ["job title", "title", "position"]);
    const jobLabel = String(titleHeader ? row.values[titleHeader] ?? "job" : "job");
    return (
      <td className="status-edit-cell">
        <StatusPicker
          busy={busy}
          jobLabel={jobLabel}
          onChange={(status) => onStatusChange(row, status)}
          rowNumber={row.excel_row}
          statuses={statuses}
          value={current}
        />
      </td>
    );
  }

  if (isUrlHeader(header)) {
    const href = row.links[header];
    if (href) {
      return (
        <td>
          <a className="plain-text-link" href={href} rel="noopener noreferrer" target="_blank">
            {textValue(value) === "—" ? href : textValue(value)}
          </a>
        </td>
      );
    }
  }

  if (isResumeHeader(header) && String(value ?? "").toLowerCase().endsWith(".pdf")) {
    return (
      <td>
        <a className="plain-text-link" href={resumeUrl(row)} rel="noopener noreferrer" target="_blank">
          {String(value)}
        </a>
      </td>
    );
  }

  const scoreKind = isScoreHeader(header);
  if (scoreKind) {
    return <td><ScoreBadge kind={scoreKind} value={value} /></td>;
  }

  if (isDateHeader(header)) {
    return <td className="date-cell">{formatDate(value)}</td>;
  }

  if (normalizeHeader(header).startsWith("duplicate")) {
    const duplicate = String(value ?? "") === "Duplicate";
    return (
      <td>
        <span className={`duplicate-badge ${duplicate ? "is-duplicate" : "is-unique"}`}>
          {textValue(value)}
        </span>
      </td>
    );
  }

  const isNote = ["note", "notes", "reason"].includes(normalizeHeader(header));
  return (
    <td className={isNote ? "note-cell" : ""} title={String(value ?? "")}>
      {textValue(value)}
    </td>
  );
}

function ApplicationTable({
  data,
  sort,
  direction,
  busyId,
  columnWidths,
  onColumnResize,
  onSort,
  onStatusChange,
}: {
  data: ApplicationsData;
  sort: string;
  direction: "asc" | "desc";
  busyId: string | null;
  columnWidths: Record<string, number>;
  onColumnResize: (header: string, width: number) => void;
  onSort: (header: string) => void;
  onStatusChange: (row: ApplicationRow, status: string) => void;
}) {
  const tableWidth = Math.max(
    1450,
    48 + data.headers.reduce(
      (total, header) => total + (columnWidths[header] ?? defaultColumnWidth(header)),
      0,
    ),
  );

  return (
    <div className="all-data-table-wrap">
      <table className="feed-table all-data-table" style={{ width: tableWidth }}>
        <colgroup>
          <col style={{ width: 48 }} />
          {data.headers.map((header) => (
            <col
              key={header}
              style={{ width: columnWidths[header] ?? defaultColumnWidth(header) }}
            />
          ))}
        </colgroup>
        <thead>
          <tr>
            <th className="row-number-heading">#</th>
            {data.headers.map((header) => (
              <th
                aria-sort={
                  sort === header
                    ? direction === "asc" ? "ascending" : "descending"
                    : "none"
                }
                key={header}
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
                  busy={busyId === row.id}
                  header={header}
                  key={header}
                  onStatusChange={onStatusChange}
                  row={row}
                  statuses={data.statuses}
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
  const [direction, setDirection] = useState<"asc" | "desc">("desc");
  const [columnWidths, setColumnWidths] = useState<Record<string, number>>(storedColumnWidths);
  const [data, setData] = useState<ApplicationsData | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    const queryFilter = searchParams.get("filter") ?? "ALL";
    setFilter(queryFilter);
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
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Could not load applications.");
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

  const updateFilter = (value: string) => {
    setFilter(value);
    setPage(1);
    setSearchParams(value === "ALL" ? {} : { filter: value });
  };

  const handleSort = (header: string) => {
    if (sort === header) {
      setDirection((current) => current === "asc" ? "desc" : "asc");
    } else {
      setSort(header);
      setDirection(header === "Date" ? "desc" : "asc");
    }
    setPage(1);
  };

  const handleStatusChange = async (row: ApplicationRow, status: string) => {
    if (!data || !status) return;
    setBusyId(row.id);
    setNotice("");
    setError("");
    try {
      await updateStatus(row.id, status, data.version);
      setNotice(`Status saved to applications.xlsm as “${status}”.`);
      setReload((value) => value + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not update this application's status.");
      setReload((value) => value + 1);
    } finally {
      setBusyId(null);
    }
  };

  if (!data && error) {
    return <ErrorState message={error} onRetry={() => setReload((value) => value + 1)} />;
  }
  if (!data) return <LoadingState label="Reading applications.xlsm…" />;

  const statusHeader = data.headers.find((header) => isStatusHeader(header));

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
              SOURCE: DATA/APPLICATIONS.XLSM
            </div>
            <span className="row-count">{rowCountLabel}</span>
          </div>
          <div className="filter-pills" role="group" aria-label="Filter applications by status">
            {FILTERS.map((item) => (
              <button
                className={`filter-btn${filter.toLowerCase() === item.toLowerCase() ? " active" : ""}`}
                key={item}
                onClick={() => updateFilter(item)}
                type="button"
              >
                {item === "ALL" ? "All" : item}
              </button>
            ))}
          </div>
          <div className="table-search-actions">
            <input
              aria-label="Search all application columns"
              className="search-box"
              onChange={(event) => setSearchInput(event.target.value)}
              placeholder="Search any column…"
              value={searchInput}
            />
          </div>
        </div>

        {notice ? <div className="success-banner" role="status">{notice}</div> : null}
        {error ? <div className="inline-warning" role="alert">{error}</div> : null}
        {!statusHeader ? (
          <div className="inline-warning" role="status">
            This workbook is missing a Status column; status editing is unavailable.
          </div>
        ) : null}
        <ApplicationTable
          busyId={busyId}
          columnWidths={columnWidths}
          data={data}
          direction={direction}
          onColumnResize={(header, width) => {
            setColumnWidths((current) => ({ ...current, [header]: width }));
          }}
          onSort={handleSort}
          onStatusChange={handleStatusChange}
          sort={sort}
        />
        <div className="pagination-bar">
          <span>
            Page {data.page} of {Math.max(data.totalPages, 1)} · {data.total.toLocaleString()} applications
          </span>
          <div className="pagination-actions">
            <button
              className="button button-secondary"
              disabled={data.page <= 1}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
              type="button"
            >
              Previous
            </button>
            <button
              className="button button-secondary"
              disabled={!data.totalPages || data.page >= data.totalPages}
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
