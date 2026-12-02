"""SQLite job history with a macro-enabled Excel workbook for applications."""
import csv
import datetime
import re
import sqlite3
from contextlib import contextmanager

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
_excel_batch_depth = 0
_pending_excel_records = []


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


def record(platform, job_id, title="", company="", url="", status="", score=None, resume="", note="", fit=None,
           company_job_id=""):
    del company_job_id
    note = _clean_job_id_note(note)
    row = dict(platform=platform, job_id=job_id, title=title, company=company, url=url, status=status,
               score=score, fit=fit, resume=str(resume or ""), note=note,
               at=datetime.datetime.now().astimezone().replace(tzinfo=None).isoformat(timespec="seconds"))
    _db.execute(f"INSERT OR REPLACE INTO jobs ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})",
                [row[c] for c in COLS])
    _db.commit()
    if _excel_batch_depth:
        _pending_excel_records.append(row)
        if len(_pending_excel_records) >= 50:
            _flush_excel_records()
    else:
        export_excel(row)


@contextmanager
def batch_excel_updates():
    """Keep the workbook in sync during a run without rewriting it for every job."""
    global _excel_batch_depth
    _excel_batch_depth += 1
    try:
        yield
    finally:
        _excel_batch_depth -= 1
        if _excel_batch_depth == 0:
            _flush_excel_records()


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
    return _update_existing_workbook_batch(path, [record])


def _update_existing_workbook_batch(path, records):
    """Update tracker rows without replacing the user's workbook or manual edits."""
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

    _clean_workbook_notes(ws, columns.get("note"))

    def job_identity(job_id, url):
        match = re.search(r"/jobs/view/(\d+)", str(url or ""), re.I)
        if match:
            return "linkedin:" + match.group(1)
        if str(job_id).isdigit():
            return "linkedin:" + str(job_id)
        target = str(url or job_id or "").strip().rstrip("/")
        return target.lower()

    url_col = columns.get("url")
    inserted_rows = 0
    for record in records:
        values = {
            "date": _local_datetime(record["at"]),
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

        wanted = job_identity(record["job_id"], record["url"])
        row_num = None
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
            inserted_rows += 1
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
            cell.hyperlink = _excel_hyperlink_target(record["url"])
        if "resume" in columns and record["resume"]:
            cell = ws.cell(row_num, columns["resume"])
            if is_new or cell.value == record["resume"]:
                cell.hyperlink = Path(record["resume"]).resolve().as_uri()

    duplicate_col = _ensure_duplicate_column(ws, columns)
    for table in ws.tables.values():
        start_col, start_row, end_col, end_row = range_boundaries(table.ref)
        end_row += inserted_rows
        end_col = max(end_col, duplicate_col)
        table.ref = (f"{ws.cell(start_row, start_col).coordinate}:"
                     f"{ws.cell(end_row, end_col).coordinate}")
        if table.autoFilter:
            table.autoFilter.ref = table.ref

    _sort_rows_newest_first(ws, columns.get("date"))
    _ensure_duplicate_column(ws, columns)
    _format_date_column(ws)
    if columns.get("url") == 1:
        ws.freeze_panes = "B2"

    if url_col:
        _ensure_edge_links(ws, url_col)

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

    _build_visualise_data_sheet(wb)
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


def _excel_hyperlink_target(value):
    target = _plain_http_url(value)
    if "linkedin.com/" in target.lower():
        return "microsoft-edge:" + target
    return target


def _local_datetime(value):
    parsed = value if isinstance(value, datetime.datetime) else datetime.datetime.fromisoformat(str(value))
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone().replace(tzinfo=None)
    return parsed


def _flush_excel_records():
    if not _pending_excel_records:
        return
    from .pipeline import log

    records = list(_pending_excel_records)
    log("INFO", f"Writing {len(records)} tracker update(s) to Excel")
    path = DATA / "applications.xlsm"
    if path.exists():
        result = _update_existing_workbook_batch(path, records)
    else:
        legacy_paths = [
            DATA / "applications.xlsx",
            DATA / "applications_formatted.xlsm",
            DATA / "applications_updated.xlsx",
            DATA / "applications_updated.xlsm",
        ]
        has_legacy = any(candidate.is_file() for candidate in legacy_paths)
        path = export_excel()
        result = _update_existing_workbook_batch(path, records) if has_legacy else path
    del _pending_excel_records[:len(records)]
    log("SUCCESS", f"Excel history saved: {result}")
    return result


def _format_date_column(ws):
    date_col = next(
        (
            cell.column for cell in ws[1]
            if re.sub(r"\s+", " ", str(cell.value or "").strip().lower())
            in {"date", "when", "applied date"}
        ),
        0,
    )
    if date_col:
        for row in range(2, ws.max_row + 1):
            ws.cell(row, date_col).number_format = "ddd, mmm dd, yyyy"


def _clean_job_id_note(note):
    parts = [
        part.strip()
        for part in str(note or "").split("|")
        if part.strip() and not re.match(
            r"^(?:Duplicate ID|Job ID|Company job ID):\s*", part.strip(), re.I,
        )
    ]
    return " | ".join(parts)


def _clean_workbook_notes(ws, note_col):
    if note_col:
        for row in range(2, ws.max_row + 1):
            cell = ws.cell(row, note_col)
            cleaned = _clean_job_id_note(cell.value)
            if cleaned != str(cell.value or "").strip():
                cell.value = cleaned


def _ensure_duplicate_column(ws, columns=None):
    if columns is None:
        columns = {}
        aliases = {
            "url": {"linkedin job", "job link", "job url", "url", "link"},
            "title": {"job title", "title", "position"},
            "company": {"company", "employer"},
        }
        for cell in ws[1]:
            header = re.sub(r"\s+", " ", str(cell.value or "").strip().lower())
            for field, names in aliases.items():
                if header in names:
                    columns[field] = cell.column
                    break

    duplicate_col = next(
        (
            cell.column for cell in ws[1]
            if re.sub(r"\s+", " ", str(cell.value or "").strip().lower())
            in {"duplicate", "duplicate job", "duplicate jobs"}
        ),
        0,
    )
    if not duplicate_col:
        duplicate_col = next(
            (column for column in range(1, ws.max_column + 1) if ws.cell(1, column).value is None),
            ws.max_column + 1,
        )
        ws.cell(1, duplicate_col).value = "Duplicate job"

    url_col = ws.cell(1, columns["url"]).column_letter if columns.get("url") else None
    title_col = ws.cell(1, columns["title"]).column_letter if columns.get("title") else None
    company_col = ws.cell(1, columns["company"]).column_letter if columns.get("company") else None
    if not (url_col or (title_col and company_col)):
        return duplicate_col

    for row in range(2, ws.max_row + 1):
        checks = []
        if url_col:
            checks.append(
                f'AND({url_col}{row}<>"",{url_col}{row}<>"N/A",'
                f'COUNTIF(${url_col}:${url_col},{url_col}{row})>1)'
            )
        if title_col and company_col:
            checks.append(
                f'AND({title_col}{row}<>"",{title_col}{row}<>"N/A",'
                f'{company_col}{row}<>"",{company_col}{row}<>"N/A",'
                f'COUNTIFS(${title_col}:${title_col},{title_col}{row},'
                f'${company_col}:${company_col},{company_col}{row})>1)'
            )
        ws.cell(row, duplicate_col).value = f'=IF(OR({",".join(checks)}),"Duplicate","")'
    columns["duplicate"] = duplicate_col
    return duplicate_col

#
# def _build_visualise_data_sheet(workbook):
#     """Create a formula-driven command-center dashboard for Applications."""
#     from openpyxl.chart import BarChart, DoughnutChart, Reference
#     from openpyxl.chart.label import DataLabelList
#     from openpyxl.chart.series import DataPoint
#     from openpyxl.chart.shapes import GraphicalProperties
#     from openpyxl.formatting.rule import FormulaRule
#     from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
#     from openpyxl.utils import get_column_letter
#     from openpyxl.worksheet.datavalidation import DataValidation
#
#     if "Applications" not in workbook.sheetnames:
#         return
#     applications = workbook["Applications"]
#     columns = {}
#     aliases = {
#         "date": {"date", "when", "applied date"},
#         "status": {"status", "application status"},
#         "title": {"job title", "title", "position"},
#         "company": {"company", "employer"},
#         "duplicate": {"duplicate", "duplicate job", "duplicate jobs"},
#     }
#     for cell in applications[1]:
#         header = re.sub(r"\s+", " ", str(cell.value or "").strip().lower())
#         for field, names in aliases.items():
#             if header in names:
#                 columns[field] = cell.column
#                 break
#
#     if "Visualise Data" in workbook.sheetnames:
#         ws = workbook["Visualise Data"]
#         for merged in list(ws.merged_cells.ranges):
#             ws.unmerge_cells(str(merged))
#         if ws.max_row and ws.max_column:
#             ws.delete_rows(1, ws.max_row)
#         ws._charts.clear()
#         ws._images.clear()
#         ws.conditional_formatting._cf_rules.clear()
#         ws.data_validations.dataValidation.clear()
#         ws.row_dimensions.clear()
#         ws.column_dimensions.clear()
#     else:
#         ws = workbook.create_sheet("Visualise Data")
#
#     ws.sheet_view.showGridLines = False
#     ws.sheet_view.zoomScale = 80
#     ws.sheet_properties.tabColor = "4388E8"
#     ws.sheet_properties.pageSetUpPr.fitToPage = True
#     ws.page_setup.orientation = "landscape"
#     ws.page_setup.fitToWidth = 1
#     ws.page_setup.fitToHeight = 1
#     ws.print_area = "A1:L36"
#
#     background = PatternFill("solid", fgColor="EEF2F7")
#     nav_fill = PatternFill("solid", fgColor="101827")
#     card_fill = PatternFill("solid", fgColor="FFFFFF")
#     header_fill = PatternFill("solid", fgColor="E7EDF5")
#     base_border = Side(style="thin", color="DCE4EF")
#     for row in ws.iter_rows(min_row=1, max_row=36, min_col=1, max_col=18):
#         for cell in row:
#             cell.fill = background
#             cell.font = Font(name="Aptos", size=10, color="26364B")
#             cell.alignment = Alignment(vertical="center")
#
#     widths = {
#         "A": 5, "B": 13, "C": 12, "D": 12,
#         "E": 11, "F": 11, "G": 11, "H": 12,
#         "I": 6, "J": 11, "K": 10, "L": 13,
#         "Q": 14, "R": 12,
#     }
#     for column, width in widths.items():
#         ws.column_dimensions[column].width = width
#     ws.column_dimensions["Q"].hidden = True
#     ws.column_dimensions["R"].hidden = True
#
#     ws.merge_cells("A1:F1")
#     ws.merge_cells("G1:I1")
#     ws.merge_cells("J1:K1")
#     ws["A1"] = "JOB APPLICATION COMMAND CENTER"
#     ws["G1"] = "VISUALISE DATA"
#     ws["J1"] = "DASHBOARD THEME"
#     for address in ("A1", "G1", "J1"):
#         ws[address].fill = nav_fill
#         ws[address].font = Font(name="Aptos", size=10, bold=True, color="FFFFFF")
#         ws[address].alignment = Alignment(vertical="center", horizontal="left", indent=1)
#     ws["A1"].font = Font(name="Aptos Display", size=13, bold=True, color="FFFFFF")
#     ws["L1"] = "Light mode"
#     ws["L1"].fill = PatternFill("solid", fgColor="356CCB")
#     ws["L1"].font = Font(name="Aptos", size=9, bold=True, color="FFFFFF")
#     ws["L1"].alignment = Alignment(horizontal="center", vertical="center")
#     theme_options = DataValidation(type="list", formula1='"Light mode,Dark mode"', allow_blank=False)
#     theme_options.promptTitle = "Dashboard theme"
#     theme_options.prompt = "Choose Light mode or Dark mode."
#     theme_options.error = "Choose Light mode or Dark mode."
#     ws.add_data_validation(theme_options)
#     theme_options.add(ws["L1"])
#     ws.row_dimensions[1].height = 34
#     ws.row_dimensions[2].height = 8
#
#     status_col = get_column_letter(columns["status"]) if columns.get("status") else None
#     date_col = get_column_letter(columns["date"]) if columns.get("date") else None
#     title_col = get_column_letter(columns["title"]) if columns.get("title") else None
#     company_col = get_column_letter(columns["company"]) if columns.get("company") else None
#     duplicate_col = get_column_letter(columns["duplicate"]) if columns.get("duplicate") else None
#     status_range = f"'Applications'!${status_col}:${status_col}" if status_col else None
#     date_range = f"'Applications'!${date_col}:${date_col}" if date_col else None
#     title_range = f"'Applications'!${title_col}:${title_col}" if title_col else None
#
#     def status_count(*statuses):
#         if not status_range:
#             return "=0"
#         return "=" + "+".join(
#             f'COUNTIF({status_range},"{status}")' for status in statuses
#         )
#
#     applied_count = status_count("Applied")
#     pending_count = status_count("Apply Manually", "Draft-Saved", "Draft-Local", "Pending")
#     error_count = status_count("Error", "Stuck", "Login Error", "Invalid URL")
#     excluded_count = status_count("Excluded", "Low-Fit", "Low Fit", "Low-Match", "Low Match")
#     total_count = f'=MAX(COUNTA({title_range})-1,0)' if title_range else "=0"
#     active_count = f"={applied_count[1:]}+{pending_count[1:]}"
#     other_count = (
#         f"=MAX({total_count[1:]}-{applied_count[1:]}-{pending_count[1:]}"
#         f"-{error_count[1:]}-{excluded_count[1:]},0)"
#     )
#     applied_today = (
#         f'=COUNTIFS({status_range},"Applied",{date_range},">="&TODAY(),'
#         f'{date_range},"<"&TODAY()+1)'
#         if status_range and date_range else "=0"
#     )
#     applied_week = (
#         f'=COUNTIFS({status_range},"Applied",{date_range},">="&TODAY()-WEEKDAY(TODAY(),2)+1,'
#         f'{date_range},"<"&TODAY()-WEEKDAY(TODAY(),2)+8)'
#         if status_range and date_range else "=0"
#     )
#     applied_month = (
#         f'=COUNTIFS({status_range},"Applied",{date_range},">="&DATE(YEAR(TODAY()),MONTH(TODAY()),1),'
#         f'{date_range},"<"&DATE(YEAR(TODAY()),MONTH(TODAY())+1,1))'
#         if status_range and date_range else "=0"
#     )
#
#     def add_card(start_col, end_col, label_row, label, formula, subtitle, accent):
#         start = get_column_letter(start_col)
#         end = get_column_letter(end_col)
#         value_row = label_row + 1
#         subtitle_row = label_row + 2
#         ws.merge_cells(f"{start}{label_row}:{end}{label_row}")
#         ws.merge_cells(f"{start}{value_row}:{end}{value_row}")
#         ws.merge_cells(f"{start}{subtitle_row}:{end}{subtitle_row}")
#         for row in range(label_row, subtitle_row + 1):
#             for col in range(start_col, end_col + 1):
#                 cell = ws.cell(row, col)
#                 cell.fill = card_fill
#                 cell.border = Border(
#                     left=Side(style="medium", color=accent) if col == start_col else Side(),
#                     right=base_border if col == end_col else Side(),
#                     bottom=base_border,
#                 )
#         label_cell = ws[f"{start}{label_row}"]
#         label_cell.value = label
#         label_cell.font = Font(name="Aptos", size=9, bold=True, color="607086")
#         label_cell.alignment = Alignment(vertical="center", horizontal="left", indent=1)
#         value_cell = ws[f"{start}{value_row}"]
#         value_cell.value = formula
#         value_cell.font = Font(name="Aptos Display", size=22, bold=True, color=accent)
#         value_cell.alignment = Alignment(vertical="center", horizontal="left", indent=1)
#         subtitle_cell = ws[f"{start}{subtitle_row}"]
#         subtitle_cell.value = subtitle
#         subtitle_cell.font = Font(name="Aptos", size=8, color="64748B")
#         subtitle_cell.alignment = Alignment(vertical="center", horizontal="left", indent=1)
#         ws.row_dimensions[label_row].height = 18
#         ws.row_dimensions[value_row].height = 27
#         ws.row_dimensions[subtitle_row].height = 17
#
#     top_cards = [
#         (1, 3, "TODAY", applied_today, '="On "&TEXT(TODAY(),"d mmm yyyy")', "4388E8"),
#         (4, 6, "THIS WEEK", applied_week, "Mon-Sun window", "16B8C6"),
#         (7, 9, "THIS MONTH", applied_month, '=TEXT(TODAY(),"mmm yyyy")', "596FC4"),
#         (10, 12, "TOTAL JOBS", total_count, "All tracked applications", "5865B8"),
#     ]
#     for card in top_cards:
#         add_card(*card[:2], 3, *card[2:])
#
#     pipeline_cards = [
#         (1, 4, "PENDING", pending_count, "Awaiting review / action", "F2B447"),
#         (5, 8, "ERROR", error_count, "Action required", "E45858"),
#         (9, 12, "ACTIVE PIPELINE", active_count, "Applied + awaiting action", "20A387"),
#     ]
#     for card in pipeline_cards:
#         add_card(*card[:2], 7, *card[2:])
#     ws.row_dimensions[6].height = 8
#     ws.row_dimensions[10].height = 8
#
#     ws.merge_cells("A11:F11")
#     ws.merge_cells("G11:L11")
#     ws["A11"] = "DAILY APPLICATION VELOCITY (LAST 7 DAYS)"
#     ws["G11"] = "APPLICATION STATUS MIX"
#     for cell in (ws["A11"], ws["G11"]):
#         cell.fill = card_fill
#         cell.font = Font(name="Aptos", size=9, bold=True, color="26364B")
#         cell.alignment = Alignment(vertical="center", horizontal="left", indent=1)
#         cell.border = Border(left=Side(style="medium", color="4388E8"), bottom=base_border)
#     ws.row_dimensions[11].height = 24
#     for row in range(12, 24):
#         for col in range(1, 13):
#             cell = ws.cell(row, col)
#             cell.fill = card_fill
#             cell.border = Border(bottom=base_border)
#     ws.row_dimensions[24].height = 8
#
#     ws["Q1"] = "DATE"
#     ws["R1"] = "APPLIED"
#     for offset, row in enumerate(range(2, 9)):
#         ws.cell(row, 17, f"=TODAY()-{6 - offset}")
#         ws.cell(row, 17).number_format = "ddd"
#         if status_range and date_range:
#             ws.cell(
#                 row,
#                 18,
#                 f'=COUNTIFS({status_range},"Applied",{date_range},">="&Q{row},{date_range},"<"&Q{row}+1)',
#             )
#         else:
#             ws.cell(row, 18, "=0")
#
#     status_mix = [
#         ("Applied", applied_count),
#         ("Pending", pending_count),
#         ("Error", error_count),
#         ("Excluded", excluded_count),
#         ("Other / dry run", other_count),
#     ]
#     ws["Q10"] = "STATUS"
#     ws["R10"] = "JOBS"
#     for row, (label, formula) in enumerate(status_mix, start=11):
#         ws.cell(row, 17, label)
#         ws.cell(row, 18, formula)
#
#     velocity = BarChart()
#     velocity.type = "col"
#     velocity.style = 10
#     velocity.height = 7.2
#     velocity.width = 12
#     velocity.legend = None
#     velocity.y_axis.title = "Jobs"
#     velocity.x_axis.title = "Date"
#     velocity.add_data(Reference(ws, min_col=18, min_row=1, max_row=8), titles_from_data=True)
#     velocity.set_categories(Reference(ws, min_col=17, min_row=2, max_row=8))
#     velocity.dataLabels = DataLabelList()
#     velocity.dataLabels.showVal = True
#     velocity.series[0].graphicalProperties.solidFill = "4388E8"
#     ws.add_chart(velocity, "A12")
#
#     status_chart = DoughnutChart()
#     status_chart.style = 10
#     status_chart.height = 7.2
#     status_chart.width = 12
#     status_chart.holeSize = 62
#     status_chart.firstSliceAng = 270
#     status_chart.add_data(Reference(ws, min_col=18, min_row=10, max_row=15), titles_from_data=True)
#     status_chart.set_categories(Reference(ws, min_col=17, min_row=11, max_row=15))
#     status_chart.dataLabels = DataLabelList()
#     status_chart.dataLabels.showPercent = True
#     status_chart.legend.position = "r"
#     slice_colors = ("4388E8", "F2B447", "E45858", "64748B", "20A387")
#     status_chart.series[0].data_points = [
#         DataPoint(idx=index, spPr=GraphicalProperties(solidFill=color))
#         for index, color in enumerate(slice_colors)
#     ]
#     ws.add_chart(status_chart, "G12")
#
#     ws.merge_cells("A25:L25")
#     ws["A25"] = "RECENT APPLICATIONS - LIVE FEED"
#     ws["A25"].fill = nav_fill
#     ws["A25"].font = Font(name="Aptos", size=10, bold=True, color="FFFFFF")
#     ws["A25"].alignment = Alignment(vertical="center", horizontal="left", indent=1)
#     ws.row_dimensions[25].height = 27
#     headers = [
#         ("A26", "#"),
#         ("B26:D26", "JOB TITLE"),
#         ("E26:G26", "COMPANY"),
#         ("H26:I26", "DATE"),
#         ("J26:K26", "STATUS"),
#         ("L26", "DUPLICATE"),
#     ]
#     for address, label in headers:
#         if ":" in address:
#             ws.merge_cells(address)
#         cell = ws[address.split(":")[0]]
#         cell.value = label
#         cell.fill = header_fill
#         cell.font = Font(name="Aptos", size=8, bold=True, color="52647A")
#         cell.alignment = Alignment(vertical="center", horizontal="left", indent=1)
#         cell.border = Border(bottom=Side(style="medium", color="CCD7E5"))
#     ws.row_dimensions[26].height = 20
#
#     for row in range(27, 37):
#         source_index = f"ROW(A{row - 26})+1"
#         ws.merge_cells(f"B{row}:D{row}")
#         ws.merge_cells(f"E{row}:G{row}")
#         ws.merge_cells(f"H{row}:I{row}")
#         ws.merge_cells(f"J{row}:K{row}")
#         ws.cell(row, 1, row - 26)
#         source_fields = (
#             (2, title_col),
#             (5, company_col),
#             (8, date_col),
#             (10, status_col),
#         )
#         for target_col, source_col in source_fields:
#             target = ws.cell(row, target_col)
#             if source_col:
#                 source_range = f"'Applications'!${source_col}:${source_col}"
#                 target.value = (
#                     f'=IFERROR(IF(INDEX({source_range},{source_index})=0,"",'
#                     f'INDEX({source_range},{source_index})),"")'
#                 )
#             else:
#                 target.value = '=""'
#         duplicate_cell = ws.cell(row, 12)
#         if duplicate_col and title_col:
#             duplicate_range = f"'Applications'!${duplicate_col}:${duplicate_col}"
#             source_title_range = f"'Applications'!${title_col}:${title_col}"
#             duplicate_cell.value = (
#                 f'=IFERROR(IF(INDEX({source_title_range},{source_index})="","",'
#                 f'IF(INDEX({duplicate_range},{source_index})="Duplicate","Duplicate","Unique")),"")'
#             )
#         else:
#             duplicate_cell.value = '=""'
#         for col in range(1, 13):
#             cell = ws.cell(row, col)
#             cell.fill = card_fill
#             cell.font = Font(name="Aptos", size=8, color="26364B")
#             cell.alignment = Alignment(vertical="center", horizontal="left", indent=1)
#             cell.border = Border(bottom=base_border)
#         ws.cell(row, 1).alignment = Alignment(horizontal="center", vertical="center")
#         ws.cell(row, 8).number_format = "d mmm yyyy"
#         ws.cell(row, 10).alignment = Alignment(horizontal="center", vertical="center")
#         ws.cell(row, 12).alignment = Alignment(horizontal="center", vertical="center")
#         ws.row_dimensions[row].height = 22
#
#     applied_rule = FormulaRule(
#         formula=['$J27="Applied"'],
#         fill=PatternFill("solid", fgColor="C6EFCE"),
#         font=Font(color="006100", bold=True),
#         stopIfTrue=True,
#     )
#     pending_rule = FormulaRule(
#         formula=['OR($J27="Apply Manually",$J27="Draft-Saved",$J27="Draft-Local",$J27="Pending")'],
#         fill=PatternFill("solid", fgColor="FFEB9C"),
#         font=Font(color="9C6500", bold=True),
#         stopIfTrue=True,
#     )
#     error_rule = FormulaRule(
#         formula=['OR($J27="Error",$J27="Stuck",$J27="Login Error",$J27="Invalid URL")'],
#         fill=PatternFill("solid", fgColor="FFC7CE"),
#         font=Font(color="9C0006", bold=True),
#         stopIfTrue=True,
#     )
#     excluded_rule = FormulaRule(
#         formula=['OR($J27="Excluded",$J27="Low-Fit",$J27="Low-Match",$J27="Closed")'],
#         fill=PatternFill("solid", fgColor="E2E8F0"),
#         font=Font(color="475569", bold=True),
#         stopIfTrue=True,
#     )
#     duplicate_rule = FormulaRule(
#         formula=['$L27="Duplicate"'],
#         fill=PatternFill("solid", fgColor="FFC7CE"),
#         font=Font(color="9C0006", bold=True),
#         stopIfTrue=True,
#     )
#     unique_rule = FormulaRule(
#         formula=['$L27="Unique"'],
#         fill=PatternFill("solid", fgColor="C6EFCE"),
#         font=Font(color="006100"),
#         stopIfTrue=True,
#     )
#     ws.conditional_formatting.add("J27:K36", applied_rule)
#     ws.conditional_formatting.add("J27:K36", pending_rule)
#     ws.conditional_formatting.add("J27:K36", error_rule)
#     ws.conditional_formatting.add("J27:K36", excluded_rule)
#     ws.conditional_formatting.add("L27:L36", duplicate_rule)
#     ws.conditional_formatting.add("L27:L36", unique_rule)
#     ws.conditional_formatting.add(
#         "A4:L4 A8:L8",
#         FormulaRule(
#             formula=['$L$1="Dark mode"'],
#             font=Font(name="Aptos Display", size=22, bold=True, color="7DD3FC"),
#         ),
#     )
#     ws.conditional_formatting.add(
#         "A2:L36",
#         FormulaRule(
#             formula=['$L$1="Dark mode"'],
#             fill=PatternFill("solid", fgColor="101827"),
#             font=Font(color="E2E8F0"),
#         ),
#     )
#
#     workbook.calculation.fullCalcOnLoad = True
#     workbook.calculation.forceFullCalc = True
#     workbook.calculation.calcMode = "auto"
#     workbook.active = workbook.sheetnames.index("Visualise Data")
#
#
# def _new_macro_workbook(source_path=None):
#     """Load the clean workbook template and optionally copy data from a legacy workbook."""
#     from copy import copy
#     from openpyxl import load_workbook
#
#     if not TEMPLATE_PATH.is_file():
#         raise FileNotFoundError(f"Macro-enabled workbook template is missing: {TEMPLATE_PATH}")
#     workbook = load_workbook(TEMPLATE_PATH, keep_vba=True)
#     if source_path is None:
#         workbook.active.title = "Applications"
#         return workbook
#
#     source = load_workbook(source_path, data_only=False)
#     template_sheet = workbook.active
#     workbook.remove(template_sheet)
#     for source_sheet in source.worksheets:
#         target_sheet = workbook.create_sheet(source_sheet.title)
#         for row in source_sheet.iter_rows():
#             for source_cell in row:
#                 target_cell = target_sheet.cell(source_cell.row, source_cell.column, source_cell.value)
#                 if source_cell.hyperlink:
#                     hyperlink = source_cell.hyperlink
#                     target = hyperlink.target or hyperlink.location
#                     if target:
#                         if "linkedin.com/" in _plain_http_url(target).lower():
#                             target = _excel_hyperlink_target(target)
#                         else:
#                             target = re.sub(r"^microsoft-edge:", "", target, flags=re.I)
#                         target_cell.hyperlink = target
#                 if source_cell.comment:
#                     target_cell.comment = copy(source_cell.comment)
#     source.close()
#     return workbook
#
#
# def _refresh_existing_workbook(path):
#     """Remove generated note IDs and add a duplicate indicator without changing other data."""
#     from openpyxl import load_workbook
#     from openpyxl.utils.cell import range_boundaries
#
#     workbook = load_workbook(path, keep_vba=path.suffix.lower() == ".xlsm")
#     ws = workbook["Applications"] if "Applications" in workbook.sheetnames else workbook.active
#     columns = {}
#     for cell in ws[1]:
#         header = re.sub(r"\s+", " ", str(cell.value or "").strip().lower())
#         if header in {"note", "notes", "reason"}:
#             columns["note"] = cell.column
#         elif header in {"linkedin job", "job link", "job url", "url", "link"}:
#             columns["url"] = cell.column
#         elif header in {"job title", "title", "position"}:
#             columns["title"] = cell.column
#         elif header in {"company", "employer"}:
#             columns["company"] = cell.column
#     _clean_workbook_notes(ws, columns.get("note"))
#     duplicate_col = _ensure_duplicate_column(ws, columns)
#     for table in ws.tables.values():
#         start_col, start_row, end_col, end_row = range_boundaries(table.ref)
#         end_col = max(end_col, duplicate_col)
#         table.ref = (f"{ws.cell(start_row, start_col).coordinate}:"
#                      f"{ws.cell(end_row, end_col).coordinate}")
#         if table.autoFilter:
#             table.autoFilter.ref = table.ref
#     if columns.get("url"):
#         _ensure_edge_links(ws, columns["url"])
#     _format_date_column(ws)
#     first_header = re.sub(r"\s+", " ", str(ws.cell(1, 1).value or "").strip().lower())
#     if first_header in {"linkedin job", "job link", "job url", "url", "link"}:
#         ws.freeze_panes = "B2"
#     _build_visualise_data_sheet(workbook)
#     try:
#         workbook.save(path)
#     except PermissionError:
#         fallback = path.with_name("applications_updated" + path.suffix)
#         workbook.save(fallback)
#         path = fallback
#     finally:
#         workbook.close()
#     return path
#
#
# def _ensure_edge_links(ws, url_col):
#     for row in range(2, ws.max_row + 1):
#         cell = ws.cell(row, url_col)
#         target = str(cell.value or "").strip()
#         if cell.hyperlink and not target.lower().startswith(("https://", "http://", "www.")):
#             target = cell.hyperlink.target or cell.hyperlink.location or target
#         target = _plain_http_url(target)
#         if target:
#             cell.hyperlink = _excel_hyperlink_target(target)
#         else:
#             cell.hyperlink = None
#
#
# def export_excel(record=None):
#     """Create or update the macro-enabled application workbook without Python styling."""
#     path = DATA / "applications.xlsm"
#     if path.exists():
#         if record:
#             return _update_existing_workbook(path, record)
#         return _refresh_existing_workbook(path)
#
#     legacy_paths = [
#         DATA / "applications.xlsx",
#         DATA / "applications_formatted.xlsm",
#         DATA / "applications_updated.xlsx",
#         DATA / "applications_updated.xlsm",
#     ]
#     existing_legacy = [candidate for candidate in legacy_paths if candidate.is_file()]
#     if existing_legacy:
#         from openpyxl.utils.cell import range_boundaries
#
#         source_path = max(existing_legacy, key=lambda candidate: candidate.stat().st_mtime_ns)
#         workbook = _new_macro_workbook(source_path)
#         ws = workbook["Applications"] if "Applications" in workbook.sheetnames else workbook.active
#         columns = {}
#         for cell in ws[1]:
#             header = re.sub(r"\s+", " ", str(cell.value or "").strip().lower())
#             if header in {"note", "notes", "reason"}:
#                 columns["note"] = cell.column
#             elif header in {"linkedin job", "job link", "job url", "url", "link"}:
#                 columns["url"] = cell.column
#         _clean_workbook_notes(ws, columns.get("note"))
#         duplicate_col = _ensure_duplicate_column(ws)
#         for table in ws.tables.values():
#             start_col, start_row, end_col, end_row = range_boundaries(table.ref)
#             end_col = max(end_col, duplicate_col)
#             table.ref = (f"{ws.cell(start_row, start_col).coordinate}:"
#                          f"{ws.cell(end_row, end_col).coordinate}")
#             if table.autoFilter:
#                 table.autoFilter.ref = table.ref
#         if columns.get("url"):
#             _ensure_edge_links(ws, columns["url"])
#         _format_date_column(ws)
#         first_header = re.sub(r"\s+", " ", str(ws.cell(1, 1).value or "").strip().lower())
#         if first_header in {"linkedin job", "job link", "job url", "url", "link"}:
#             ws.freeze_panes = "B2"
#         _build_visualise_data_sheet(workbook)
#         workbook.save(path)
#         workbook.close()
#         if record:
#             return _update_existing_workbook(path, record)
#         return path
#
#     wb = _new_macro_workbook()
#     ws = wb.active
#     headers = ["LinkedIn job", "Status", "Resume PDF", "Note", "Date", "ATS score",
#            "Fit", "Job title", "Company"]
#     ws.append(headers)
#     ws.freeze_panes = "B2"
#     rows = _db.execute(f"SELECT {','.join(COLS)} FROM jobs ORDER BY at DESC").fetchall()
#     for row in rows:
#         job = dict(zip(COLS, row))
#         status_label = str(job["status"] or "").replace("_", "-").title()
#         if status_label == "Apply-Manually":
#             status_label = "Apply Manually"
#         job_url = _plain_http_url(job["url"])
#         ws.append([job_url or "N/A", status_label, job["resume"] or "N/A",
#                    _clean_job_id_note(job["note"]) or "N/A", job["at"],
#                    job["score"] if job["score"] is not None else "-",
#                    job["fit"] if job["fit"] is not None else "-", job["title"], job["company"]])
#         job_row = ws.max_row
#         try:
#             ws.cell(job_row, 5).value = _local_datetime(job["at"])
#         except (TypeError, ValueError):
#             pass
#         if job_url:
#             ws.cell(job_row, 1).hyperlink = _excel_hyperlink_target(job_url)
#         resume_path = Path(job["resume"]) if job["resume"] else None
#         if resume_path:
#             ws.cell(job_row, 3).hyperlink = resume_path.resolve().as_uri()
#     _ensure_duplicate_column(ws)
#     _format_date_column(ws)
#     _build_visualise_data_sheet(wb)
#     try:
#         wb.save(path)
#     except PermissionError:
#         fallback = DATA / "applications_updated.xlsm"
#         wb.save(fallback)
#         wb.close()
#         return fallback
#     wb.close()
#     return path
#
#
# def write_run_summary(platform, submitted=0, dry_run=False, limit=None, counts=None):
#     """Write one timestamped CSV summary per run so you can measure real submissions."""
#     stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
#     path = RUNS_DIR / f"{platform}_{stamp}_summary.csv"
#     counts = counts or {}
#     row = [
#         "run_at",
#         "mode",
#         "limit",
#         "submitted",
#         "applied",
#         "dry_run",
#         "low_fit",
#         "low_match",
#         "error",
#     ]
#     data = [
#         datetime.datetime.now().isoformat(timespec="seconds"),
#         "Dry-Run" if dry_run else "live",
#         str(limit or ""),
#         str(submitted),
#         str(counts.get("Applied", 0)),
#         str(counts.get("Dry-Run", 0)),
#         str(counts.get("Low-Fit", 0)),
#         str(counts.get("Low-Match", 0)),
#         str(counts.get("Error", 0)),
#     ]
#     with open(path, "w", newline="") as f:
#         w = csv.writer(f)
#         w.writerow(row)
#         w.writerow(data)
#     return path
