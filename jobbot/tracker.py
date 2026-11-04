"""SQLite job history with a formatted Excel export, so applications are trackable and readable."""
import csv
import datetime
import re
import sqlite3

from pathlib import Path

from .config import DATA

COLS = ["platform", "job_id", "title", "company", "url", "status", "score", "fit", "resume", "note", "at"]
RUNS_DIR = DATA / "runs"
RUNS_DIR.mkdir(exist_ok=True)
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
    path = DATA / "applications.xlsx"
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
        wb = load_workbook(path, data_only=True, read_only=True)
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
            (cell.value, copy(cell._style), copy(cell.hyperlink), copy(cell.comment))
            for cell in ws[row][:column_count]
        ]
        for row in source_rows
    }
    dimensions = {
        row: (ws.row_dimensions[row].height, ws.row_dimensions[row].hidden,
              ws.row_dimensions[row].outlineLevel, ws.row_dimensions[row].collapsed)
        for row in source_rows
    }
    for destination, source in zip(range(2, ws.max_row + 1), source_rows):
        for column, (value, style, hyperlink, comment) in enumerate(snapshots[source], 1):
            cell = ws.cell(destination, column)
            cell.value = value
            cell._style = style
            cell.hyperlink = hyperlink
            cell.comment = comment
        height, hidden, outline_level, collapsed = dimensions[source]
        dimension = ws.row_dimensions[destination]
        dimension.height = height
        dimension.hidden = hidden
        dimension.outlineLevel = outline_level
        dimension.collapsed = collapsed


def _update_existing_workbook(path, record):
    """Update one tracker row without replacing the user's workbook or manual edits."""
    from copy import copy
    from openpyxl import load_workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils.cell import range_boundaries

    wb = load_workbook(path)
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
        row_styles = ([copy(ws.cell(2, col)._style) for col in range(1, ws.max_column + 1)]
                      if ws.max_row >= 2 else [])
        ws.insert_rows(2)
        row_num = 2
        for col, style in enumerate(row_styles, 1):
            ws.cell(row_num, col)._style = style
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

    if "date" in columns and (is_new or not ws.cell(row_num, columns["date"]).number_format):
        ws.cell(row_num, columns["date"]).number_format = "ddd, mmm dd, yyyy, hh:mm"
    if "url" in columns and is_new and record["url"]:
        cell = ws.cell(row_num, columns["url"])
        target = str(record["url"])
        cell.hyperlink = f"microsoft-edge:{target}" if "linkedin.com/" in target.lower() else target
        cell.font = Font(name="Calibri", size=11, color="0563C1", underline="single")
    if "resume" in columns and record["resume"]:
        cell = ws.cell(row_num, columns["resume"])
        if is_new or cell.value == record["resume"]:
            cell.hyperlink = Path(record["resume"]).resolve().as_uri()
            cell.font = Font(name="Calibri", size=11, color="008000", underline="single")
    status_col = columns.get("status")
    if status_col:
        status_styles = {
            "apply manually": ("DDEBF7", "1F4E78"),
            "applied": ("E2F0D9", "006100"),
            "external": ("DDEBF7", "1F4E78"),
        }
        style = status_styles.get(str(ws.cell(row_num, status_col).value or "").strip().lower())
        if style and is_new:
            fill_color, font_color = style
            ws.cell(row_num, status_col).fill = PatternFill("solid", fgColor=fill_color)
            ws.cell(row_num, status_col).font = Font(name="Calibri", size=11, bold=True, color=font_color)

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
            if target and target != "N/A":
                if target.startswith("www."):
                    target = "https://" + target
                elif not target.lower().startswith(("https://", "http://")):
                    target = "https://" + target
                cell.hyperlink = f"microsoft-edge:{target}" if "linkedin.com/" in target.lower() else target
                cell.font = Font(name="Calibri", size=11, color="0563C1", underline="single")
            else:
                cell.hyperlink = None

    resume_col = columns.get("resume")
    if resume_col:
        for row in range(2, ws.max_row + 1):
            cell = ws.cell(row, resume_col)
            path_value = str(cell.value or "").strip()
            if path_value and path_value != "N/A":
                cell.hyperlink = Path(path_value).resolve().as_uri()
                cell.font = Font(name="Calibri", size=11, color="008000", underline="single")
            else:
                cell.hyperlink = None

    note_col = columns.get("note")
    if note_col:
        for row in range(2, ws.max_row + 1):
            cell = ws.cell(row, note_col)
            cover_match = re.search(r"cover letter pdf:\s*(.+?\.pdf)(?:\s*;|$)", str(cell.value or ""), re.I)
            if cover_match:
                cell.hyperlink = Path(cover_match.group(1).strip()).resolve().as_uri()
                cell.font = Font(name="Calibri", size=11, color="0563C1", underline="single")
            elif cell.hyperlink:
                cell.hyperlink.ref = cell.coordinate

    try:
        wb.save(path)
    except PermissionError:
        fallback = path.with_name("applications_updated.xlsx")
        wb.save(fallback)
        return fallback
    return path


def export_excel(record=None):
    """Update the existing workbook in place, retaining its layout and manual edits."""
    path = DATA / "applications.xlsx"
    if record and path.exists():
        return _update_existing_workbook(path, record)

    """Create the initial formatted workbook from SQLite history."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.worksheet.table import Table, TableStyleInfo

    path = DATA / "applications.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Applications"
    band_fill = PatternFill("solid", fgColor="EAF2F8")
    status_cell_styles = {
        "Applied": ("E2F0D9", "006100"),
        "Error": ("FCE4D6", "9C0006"),
        "Stuck": ("FCE4D6", "9C0006"),
        "Draft-Saved": ("DDEBF7", "1F4E78"),
        "Draft-Local": ("DDEBF7", "1F4E78"),
        "Dry-Run": ("DDEBF7", "1F4E78"),
        "Low-Fit": ("FFF2CC", "9C6500"),
        "Low-Match": ("FFF2CC", "9C6500"),
        "Excluded": ("E7E6E6", "666666"),
        "External": ("DDEBF7", "1F4E78"),
    }
    headers = ["Date", "Status", "ATS score", "Fit", "Job title", "Company",
               "LinkedIn job", "Resume PDF", "Note"]
    ws.append(headers)
    header_fill = PatternFill("solid", fgColor="17365D")
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = Border(
            left=Side(style="medium", color="FFFFFF") if cell.column > 1 else Side(),
            right=Side(style="medium", color="FFFFFF"),
            bottom=Side(style="medium", color="FFFFFF"),
        )

    rows = _db.execute(f"SELECT {','.join(COLS)} FROM jobs ORDER BY at DESC").fetchall()
    for row in rows:
        record = dict(zip(COLS, row))
        status_label = str(record["status"] or "").replace("_", "-").title()
        ws.append([record["at"], status_label, record["score"] or "-", record["fit"] or "-",
                   record["title"], record["company"], record["url"] or "N/A",
                   record["resume"] or "N/A", record["note"] or "N/A"])
        n = ws.max_row
        try:
            from datetime import datetime
            ws.cell(n, 1).value = datetime.fromisoformat(record["at"])
            ws.cell(n, 1).number_format = "ddd, mmm dd, yyyy, hh:mm"
            ws.cell(n, 1).font = Font(name="Calibri", size=11, bold=True, color="002060")
        except (TypeError, ValueError):
            pass
        title_cell = ws.cell(n, 5)
        title_cell.font = Font(name="Calibri", size=11, bold=True, color="C00000")
        title_cell.alignment = Alignment(vertical="top", wrap_text=True)

        job_cell = ws.cell(n, 7)
        if record["url"]:
            target = str(record["url"]).strip()
            if target.startswith("www."):
                target = "https://" + target
            if not target.lower().startswith(("https://", "http://")):
                target = "https://" + target
            job_cell.value = target
            link_target = f"microsoft-edge:{target}" if "linkedin.com/" in target.lower() else target
            job_cell.hyperlink = link_target
            job_cell.font = Font(name="Calibri", size=11, color="0563C1", underline="single")

        resume_cell = ws.cell(n, 8)
        resume_path = Path(record["resume"]) if record["resume"] else None
        if resume_path:
            resume_cell.hyperlink = resume_path.resolve().as_uri()
            resume_cell.font = Font(name="Calibri", size=11, color="008000", underline="single")

        for col in (2, 3, 4, 6, 7, 8):
            ws.cell(n, col).alignment = Alignment(horizontal="center", vertical="center", wrap_text=col in (7, 8))
        ws.cell(n, 5).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.cell(n, 9).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for col in range(1, 10):
            cell = ws.cell(n, col)
            if n % 2 == 1:
                cell.fill = band_fill
            cell.border = Border(
                left=Side(style="medium", color="FFFFFF") if col > 1 else Side(),
                right=Side(style="medium", color="FFFFFF"),
                top=Side(style="medium", color="FFFFFF"),
                bottom=Side(style="medium", color="FFFFFF"),
            )
            if cell.value in ("-", "N/A"):
                cell.font = Font(name="Calibri", size=11, bold=True, color="002060")
        # Apply score colors directly so they display in viewers that do not
        # evaluate conditional formatting; the rules below cover future edits.
        score_colors = (
            (90, "E2F0D9", "006100"),
            (80, "C6E0B4", "375623"),
            (70, "FFF2CC", "9C6500"),
            (None, "FCE4D6", "9C0006"),
        )
        for col in (3, 4):
            cell = ws.cell(n, col)
            score = cell.value
            if isinstance(score, (int, float)):
                if score > 90:
                    fill_color, font_color = score_colors[0][1:]
                elif score >= 80:
                    fill_color, font_color = score_colors[1][1:]
                elif score >= 70:
                    fill_color, font_color = score_colors[2][1:]
                else:
                    fill_color, font_color = score_colors[3][1:]
                cell.fill = PatternFill("solid", fgColor="FF" + fill_color)
                cell.font = Font(name="Calibri", size=11, bold=True, color="FF" + font_color)
        status_cell = ws.cell(n, 2)
        if status_cell.value in status_cell_styles:
            fill_color, font_color = status_cell_styles[status_cell.value]
            status_cell.fill = PatternFill("solid", fgColor="FF" + fill_color)
            status_cell.font = Font(name="Calibri", size=11, bold=True, color="FF" + font_color)
        ws.row_dimensions[n].height = 24

    last_row = ws.max_row
    if last_row >= 2:
        # Color ATS and fit scores using the same four score bands.
        score_styles = [
            (">90", "E2F0D9", "006100"),
            ("80-90", "C6E0B4", "375623"),
            ("70-80", "FFF2CC", "9C6500"),
            ("<70", "FCE4D6", "9C0006"),
        ]
        for column in ("C", "D"):
            score_range = f"{column}2:{column}{last_row}"
            for band, fill_color, font_color in score_styles:
                if band == ">90":
                    formula = [f"AND(ISNUMBER({column}2),{column}2>90)"]
                elif band == "80-90":
                    formula = [f"AND(ISNUMBER({column}2),{column}2>=80,{column}2<=90)"]
                elif band == "70-80":
                    formula = [f"AND(ISNUMBER({column}2),{column}2>=70,{column}2<80)"]
                else:
                    formula = [f"AND(ISNUMBER({column}2),{column}2<70)"]
                ws.conditional_formatting.add(
                    score_range,
                    FormulaRule(formula=formula,
                                fill=PatternFill("solid", fgColor=fill_color),
                                font=Font(color=font_color, bold=True)),
                )

        # Color by status so the state is easy to scan down the sheet.
        status_styles = {
            "applied": ("E2F0D9", "006100"),
            "error": ("FCE4D6", "9C0006"),
            "stuck": ("FCE4D6", "9C0006"),
            "draft_saved": ("DDEBF7", "1F4E78"),
            "draft_local": ("DDEBF7", "1F4E78"),
            "dry_run": ("DDEBF7", "1F4E78"),
            "low_fit": ("FFF2CC", "9C6500"),
            "low_match": ("FFF2CC", "9C6500"),
            "excluded": ("E7E6E6", "666666"),
            "external": ("DDEBF7", "1F4E78"),
        }
        for status, (fill_color, font_color) in status_styles.items():
            ws.conditional_formatting.add(
                f"B2:B{last_row}",
                FormulaRule(
                    formula=[f'$B2="{status.replace("_", "-").title()}"'],
                    fill=PatternFill("solid", fgColor=fill_color),
                    font=Font(color=font_color, bold=True),
                ),
            )

    ws.freeze_panes = "B2"
    ws.sheet_view.showGridLines = False
    ws.row_dimensions[1].height = 26
    for column, width in {"A": 19, "B": 16, "C": 11, "D": 10, "E": 34,
                          "F": 26, "G": 44, "H": 44.55, "I": 30.22}.items():
        ws.column_dimensions[column].width = width
    table = Table(displayName="Table1", ref=f"A1:I{ws.max_row}")
    table.tableStyleInfo = TableStyleInfo(name="TableStyleLight2", showRowStripes=True,
                                          showColumnStripes=False)
    ws.add_table(table)
    try:
        wb.save(path)
    except PermissionError:
        # Excel locks the workbook while it is open. Keep the tracker run
        # working and provide a refreshed copy the user can open immediately.
        path = DATA / "applications_updated.xlsx"
        wb.save(path)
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
