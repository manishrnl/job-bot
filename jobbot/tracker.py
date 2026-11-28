"""SQLite job history with a macro-enabled Excel workbook for applications."""
import csv
import datetime
import re
import sqlite3

from pathlib import Path

from .config import DATA

COLS = ["platform", "job_id", "title", "company", "url", "status", "score", "fit", "resume", "note", "at"]
RUNS_DIR = DATA / "runs"
RUNS_DIR.mkdir(exist_ok=True)
TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "macros" / "tracker_template.xlsm"
_db = sqlite3.connect(DATA / "jobs.db")
_db.execute("""CREATE TABLE IF NOT EXISTS jobs (
  platform TEXT, job_id TEXT, title TEXT, company TEXT, url TEXT, status TEXT,
  score INTEGER, resume TEXT, note TEXT, at TEXT, PRIMARY KEY (platform, job_id))""")
if "fit" not in [r[1] for r in _db.execute("PRAGMA table_info(jobs)")]:
    _db.execute("ALTER TABLE jobs ADD COLUMN fit INTEGER")

# Statuses that mean "don't look at this job again". Errors/stuck are retried on the next run.
FINAL = ("applied", "low_match", "low_fit", "external", "excluded", "draft_saved", "draft_local",
         "apply_manually", "closed")
_excel_status_cache_path = None
_excel_status_cache_stamp = None
_excel_status_cache = {}


def _workbook_statuses():
    """Read job statuses from the user's workbook, including edits not present in SQLite."""
    global _excel_status_cache_path, _excel_status_cache_stamp, _excel_status_cache
    candidates = (
        DATA / "applications.xlsm",
        DATA / "applications_formatted.xlsm",
        DATA / "applications_updated.xlsm",
        DATA / "applications.xlsx",
        DATA / "applications_updated.xlsx",
    )
    path = next((candidate for candidate in candidates if candidate.exists()), candidates[0])
    try:
        stamp = path.stat().st_mtime_ns
    except OSError:
        _excel_status_cache_path, _excel_status_cache_stamp, _excel_status_cache = path, None, {}
        return _excel_status_cache
    if path == _excel_status_cache_path and stamp == _excel_status_cache_stamp:
        return _excel_status_cache

    statuses = {}
    try:
        from openpyxl import load_workbook
        wb = load_workbook(path, data_only=True, read_only=True, keep_vba=path.suffix.lower() == ".xlsm")
        ws = wb["Applications"] if "Applications" in wb.sheetnames else wb.active
        columns = {}
        for cell in ws[1]:
            header = re.sub(r"\s+", " ", str(cell.value or "").strip().lower())
            if header in {"linkedin job", "job link", "job url", "url", "link"}:
                columns["url"] = cell.column
            elif header in {"status", "application status"}:
                columns["status"] = cell.column
        if "url" in columns and "status" in columns:
            for row in ws.iter_rows(min_row=2, values_only=True):
                url = str(row[columns["url"] - 1] or "")
                match = re.search(r"/jobs/view/(\d+)", url, re.I)
                if match:
                    status = str(row[columns["status"] - 1] or "").strip().lower()
                    statuses[match.group(1)] = re.sub(r"[ -]+", "_", status)
        wb.close()
    except Exception:
        statuses = {}
    _excel_status_cache_path, _excel_status_cache_stamp, _excel_status_cache = path, stamp, statuses
    return statuses


def seen(platform, job_id, statuses=FINAL):
    if platform == "linkedin" and _workbook_statuses().get(str(job_id)) in statuses:
        return True
    q = f"SELECT 1 FROM jobs WHERE platform=? AND job_id=? AND status IN ({','.join('?' * len(statuses))})"
    return _db.execute(q, (platform, job_id, *statuses)).fetchone() is not None


def record(platform, job_id, title="", company="", url="", status="", score=None, resume="", note="", fit=None):
    row = dict(platform=platform, job_id=job_id, title=title, company=company, url=url, status=status,
               score=score, fit=fit, resume=str(resume or ""), note=note,
               at=datetime.datetime.now().isoformat(timespec="seconds"))
    _db.execute(f"INSERT OR REPLACE INTO jobs ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})",
                [row[c] for c in COLS])
    _db.commit()
    export_excel(row)


def rows(limit=50, status=None):
    q = "SELECT at, platform, status, score, fit, title, company, url FROM jobs"
    args = []
    if status:
        q += " WHERE status=?"
        args.append(status)
    return _db.execute(q + " ORDER BY at DESC LIMIT ?", (*args, limit)).fetchall()


def stats():
    today = datetime.date.today().isoformat()
    by_status = dict(_db.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status").fetchall())
    applied_today = _db.execute("SELECT COUNT(*) FROM jobs WHERE status='Applied' AND at >= ?", (today,)).fetchone()[0]
    avg = _db.execute("SELECT ROUND(AVG(score)) FROM jobs WHERE status='Applied'").fetchone()[0]
    per_day = _db.execute("SELECT substr(at,1,10) d, COUNT(*) FROM jobs WHERE status='Applied' "
                          "GROUP BY d ORDER BY d DESC LIMIT 14").fetchall()
    by_platform = dict(_db.execute("SELECT platform, COUNT(*) FROM jobs WHERE status='Applied' GROUP BY platform").fetchall())
    return dict(by_status=by_status, applied_today=applied_today, avg_score=avg, per_day=per_day,
                by_platform=by_platform, total_applied=by_status.get("Applied", 0))


def _sort_rows_newest_first(ws, date_col):
    if not date_col or ws.max_row < 3:
        return

    def date_key(value):
        try:
            if isinstance(value, datetime.datetime):
                parsed = value
            elif isinstance(value, datetime.date):
                parsed = datetime.datetime.combine(value, datetime.time.min)
            else:
                parsed = datetime.datetime.fromisoformat(str(value))
            if parsed.tzinfo:
                parsed = parsed.astimezone(datetime.timezone.utc).replace(tzinfo=None)
            return parsed.toordinal() * 86400 + parsed.hour * 3600 + parsed.minute * 60 + parsed.second
        except (TypeError, ValueError):
            return float("-inf")

    order = sorted(
        ((date_key(ws.cell(row, date_col).value), row) for row in range(2, ws.max_row + 1)),
        key=lambda item: (item[0], -item[1]),
        reverse=True,
    )
    source_rows = [source for _, source in order]
    if source_rows == list(range(2, ws.max_row + 1)):
        return

    from copy import copy

    column_count = ws.max_column
    snapshots = {
        row: [
            (cell.value, copy(cell.hyperlink), copy(cell.comment))
            for cell in ws[row][:column_count]
        ]
        for row in source_rows
    }
    for destination, source in zip(range(2, ws.max_row + 1), source_rows):
        for column, (value, hyperlink, comment) in enumerate(snapshots[source], 1):
            cell = ws.cell(destination, column)
            cell.value = value
            cell.hyperlink = hyperlink
            cell.comment = comment


def _update_existing_workbook(path, record):
    """Update one tracker row without replacing the user's workbook or manual edits."""
    from openpyxl import load_workbook
    from openpyxl.utils.cell import range_boundaries

    wb = load_workbook(path, keep_vba=path.suffix.lower() == ".xlsm")
    ws = wb["Applications"] if "Applications" in wb.sheetnames else wb.active
    aliases = {
        "date": {"date", "when", "applied date"},
        "score": {"ats score", "score"},
        "fit": {"fit", "fit score"},
        "title": {"job title", "title", "position"},
        "company": {"company", "employer"},
        "url": {"linkedin job", "job link", "job url", "url", "link"},
        "status": {"status", "application status"},
        "resume": {"resume pdf", "resume", "cv"},
        "note": {"note", "notes", "reason"},
    }
    columns = {}
    for cell in ws[1]:
        header = re.sub(r"\s+", " ", str(cell.value or "").strip().lower())
        for field, names in aliases.items():
            if header in names:
                columns[field] = cell.column
                break

    values = {
        "date": datetime.datetime.fromisoformat(record["at"]),
        "score": record["score"] if record["score"] is not None else "-",
        "fit": record["fit"] if record["fit"] is not None else "-",
        "title": record["title"],
        "company": record["company"],
        "url": record["url"] or "N/A",
        "status": {"apply_manually": "Apply Manually"}.get(
            str(record["status"]).lower().replace("-", "_").replace(" ", "_"),
            str(record["status"] or "").replace("_", "-").title()),
        "resume": record["resume"] or "N/A",
        "note": record["note"] or "N/A",
    }

    def job_identity(job_id, url):
        match = re.search(r"/jobs/view/(\d+)", str(url or ""), re.I)
        if match:
            return "linkedin:" + match.group(1)
        if str(job_id).isdigit():
            return "linkedin:" + str(job_id)
        target = str(url or job_id or "").strip().rstrip("/")
        return target.lower()

    wanted = job_identity(record["job_id"], record["url"])
    row_num = None
    url_col = columns.get("url")
    if url_col:
        for index in range(2, ws.max_row + 1):
            cell = ws.cell(index, url_col)
            target = cell.value
            if not target and cell.hyperlink:
                target = re.sub(r"^microsoft-edge:", "", cell.hyperlink.target, flags=re.I)
            if job_identity("", target) == wanted:
                row_num = index
                break

    is_new = row_num is None
    if is_new:
        ws.insert_rows(2)
        row_num = 2
    else:
        # A manually corrected outcome must not be reverted by a later tracker write.
        status_col = columns.get("status")
        manual_status = str(ws.cell(row_num, status_col).value or "").strip().lower() if status_col else ""
        preserve_status = manual_status in {"applied", "closed"}
        bot_statuses = {
            "external", "error", "stuck", "draft-saved", "draft-local", "dry-run",
            "low-fit", "low-match", "excluded", "apply manually",
        }
        fill_only = {"date", "score", "fit", "title", "company", "url", "resume", "note"}
        for field in fill_only:
            col = columns.get(field)
            if not col:
                continue
            cell = ws.cell(row_num, col)
            should_refresh = manual_status in bot_statuses and field in {"date", "note"}
            if (should_refresh or cell.value in (None, "", "-", "N/A")) and values[field] not in (None, "", "-", "N/A"):
                cell.value = values[field]
        if status_col and not preserve_status:
            if manual_status in bot_statuses or not manual_status:
                ws.cell(row_num, status_col).value = values["status"]

    for field, col in columns.items():
        if is_new:
            ws.cell(row_num, col).value = values[field]

    if "url" in columns and is_new and record["url"]:
        cell = ws.cell(row_num, columns["url"])
        target = re.sub(r"^microsoft-edge:", "", str(record["url"]), flags=re.I)
        cell.hyperlink = target
    if "resume" in columns and record["resume"]:
        cell = ws.cell(row_num, columns["resume"])
        if is_new or cell.value == record["resume"]:
            cell.hyperlink = Path(record["resume"]).resolve().as_uri()

    for table in ws.tables.values():
        start_col, start_row, end_col, end_row = range_boundaries(table.ref)
        end_row += int(is_new)
        table.ref = (f"{ws.cell(start_row, start_col).coordinate}:"
                     f"{ws.cell(max(row_num, end_row), end_col).coordinate}")
        if table.autoFilter:
            table.autoFilter.ref = table.ref

    _sort_rows_newest_first(ws, columns.get("date"))

    if url_col:
        for row in range(2, ws.max_row + 1):
            cell = ws.cell(row, url_col)
            target = str(cell.value or "").strip()
            if cell.hyperlink and not target.lower().startswith(("https://", "http://", "www.")):
                target = cell.hyperlink.target or cell.hyperlink.location or target
            target = _plain_http_url(target)
            if target:
                cell.hyperlink = target
            else:
                cell.hyperlink = None

    resume_col = columns.get("resume")
    if resume_col:
        for row in range(2, ws.max_row + 1):
            cell = ws.cell(row, resume_col)
            path_value = str(cell.value or "").strip()
            if path_value and path_value != "N/A":
                cell.hyperlink = Path(path_value).resolve().as_uri()
            else:
                cell.hyperlink = None

    note_col = columns.get("note")
    if note_col:
        for row in range(2, ws.max_row + 1):
            cell = ws.cell(row, note_col)
            cover_match = re.search(r"cover letter pdf:\s*(.+?\.pdf)(?:\s*;|$)", str(cell.value or ""), re.I)
            if cover_match:
                cell.hyperlink = Path(cover_match.group(1).strip()).resolve().as_uri()
            elif cell.hyperlink:
                cell.hyperlink.ref = cell.coordinate

    try:
        wb.save(path)
    except PermissionError:
        fallback = path.with_name("applications_updated" + path.suffix)
        wb.save(fallback)
        path = fallback
    finally:
        wb.close()
    return path


def _plain_http_url(value):
    target = re.sub(r"^microsoft-edge:", "", str(value or "").strip(), flags=re.I)
    if not target or target.upper() == "N/A":
        return ""
    if target.lower().startswith("www."):
        return "https://" + target
    if not target.lower().startswith(("https://", "http://")):
        return "https://" + target
    return target


def _new_macro_workbook(source_path=None):
    """Load the clean workbook template and optionally copy data from a legacy workbook."""
    from copy import copy
    from openpyxl import load_workbook

    if not TEMPLATE_PATH.is_file():
        raise FileNotFoundError(f"Macro-enabled workbook template is missing: {TEMPLATE_PATH}")
    workbook = load_workbook(TEMPLATE_PATH, keep_vba=True)
    if source_path is None:
        workbook.active.title = "Applications"
        return workbook

    source = load_workbook(source_path, data_only=False)
    template_sheet = workbook.active
    workbook.remove(template_sheet)
    for source_sheet in source.worksheets:
        target_sheet = workbook.create_sheet(source_sheet.title)
        for row in source_sheet.iter_rows():
            for source_cell in row:
                target_cell = target_sheet.cell(source_cell.row, source_cell.column, source_cell.value)
                if source_cell.hyperlink:
                    hyperlink = source_cell.hyperlink
                    target = hyperlink.target or hyperlink.location
                    if target:
                        target = re.sub(r"^microsoft-edge:", "", target, flags=re.I)
                        target_cell.hyperlink = target
                if source_cell.comment:
                    target_cell.comment = copy(source_cell.comment)
    source.close()
    return workbook


def export_excel(record=None):
    """Create or update the macro-enabled application workbook without Python styling."""
    path = DATA / "applications.xlsm"
    if path.exists():
        if record:
            return _update_existing_workbook(path, record)
        return path

    legacy_paths = [
        DATA / "applications.xlsx",
        DATA / "applications_formatted.xlsm",
        DATA / "applications_updated.xlsx",
        DATA / "applications_updated.xlsm",
    ]
    existing_legacy = [candidate for candidate in legacy_paths if candidate.is_file()]
    if existing_legacy:
        source_path = max(existing_legacy, key=lambda candidate: candidate.stat().st_mtime_ns)
        workbook = _new_macro_workbook(source_path)
        workbook.save(path)
        workbook.close()
        if record:
            return _update_existing_workbook(path, record)
        return path

    wb = _new_macro_workbook()
    ws = wb.active
    headers = ["Date", "Status", "ATS score", "Fit", "Job title", "Company",
               "LinkedIn job", "Resume PDF", "Note"]
    ws.append(headers)
    rows = _db.execute(f"SELECT {','.join(COLS)} FROM jobs ORDER BY at DESC").fetchall()
    for row in rows:
        job = dict(zip(COLS, row))
        status_label = str(job["status"] or "").replace("_", "-").title()
        if status_label == "Apply-Manually":
            status_label = "Apply Manually"
        job_url = _plain_http_url(job["url"])
        ws.append([job["at"], status_label, job["score"] if job["score"] is not None else "-",
                   job["fit"] if job["fit"] is not None else "-", job["title"], job["company"],
                   job_url or "N/A", job["resume"] or "N/A", job["note"] or "N/A"])
        job_row = ws.max_row
        try:
            ws.cell(job_row, 1).value = datetime.datetime.fromisoformat(job["at"])
        except (TypeError, ValueError):
            pass
        if job_url:
            ws.cell(job_row, 7).hyperlink = job_url
        resume_path = Path(job["resume"]) if job["resume"] else None
        if resume_path:
            ws.cell(job_row, 8).hyperlink = resume_path.resolve().as_uri()
    try:
        wb.save(path)
    except PermissionError:
        fallback = DATA / "applications_updated.xlsm"
        wb.save(fallback)
        wb.close()
        return fallback
    wb.close()
    return path


def write_run_summary(platform, submitted=0, dry_run=False, limit=None, counts=None):
    """Write one timestamped CSV summary per run so you can measure real submissions."""
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = RUNS_DIR / f"{platform}_{stamp}_summary.csv"
    counts = counts or {}
    row = [
        "run_at",
        "mode",
        "limit",
        "submitted",
        "applied",
        "dry_run",
        "low_fit",
        "low_match",
        "error",
    ]
    data = [
        datetime.datetime.now().isoformat(timespec="seconds"),
        "Dry-Run" if dry_run else "live",
        str(limit or ""),
        str(submitted),
        str(counts.get("Applied", 0)),
        str(counts.get("Dry-Run", 0)),
        str(counts.get("Low-Fit", 0)),
        str(counts.get("Low-Match", 0)),
        str(counts.get("Error", 0)),
    ]
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(row)
        w.writerow(data)
    return path
