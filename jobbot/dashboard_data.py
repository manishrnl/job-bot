"""Read and update the local Excel application history for the browser dashboard."""
from __future__ import annotations

import datetime as dt
import csv
import hashlib
import json
import os
import re
import tempfile
import threading
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK_PATH = ROOT / "data" / "applications.xlsm"
PENDING_STATUSES = {"apply manually", "draft"}
ERROR_STATUSES = {"error", "invalid url"}
EXCLUDED_STATUSES = {"low-fit", "2+ years of exp."}
STATUS_OPTIONS = (
    "All",
    "Applied",
    "Apply Manually",
    "Asks For Money",
    "Closed",
    "Draft",
    "Error",
    "External",
    "Invalid URL",
    "Low-Fit",
    "2+ Years Of Exp.",
    "Other",
    "Requires VISA",
)
STATUS_COLORS = {
    "Applied": "#3b82f6",
    "Pending": "#f59e0b",
    "Error": "#ef4444",
    "Excluded": "#64748b",
    "Other": "#8b5cf6",
}


class DashboardWorkbookError(Exception):
    """Base error for dashboard workbook operations."""


class WorkbookConflict(DashboardWorkbookError):
    """The workbook changed after the browser loaded the record."""


class WorkbookBusy(DashboardWorkbookError):
    """The workbook cannot be replaced, usually because Excel has it open."""


class InvalidStatus(DashboardWorkbookError):
    """A status was not present in the workbook's supported status list."""


def _normalize_header(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def deduplicate_jobs_csv(path: Path) -> int:
    """Keep the first CSV row for each non-empty Link value and rewrite the file."""
    csv_path = Path(path)
    with csv_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        records = list(csv.reader(csv_file))
    if not records:
        return 0

    headers = [str(header).strip() for header in records[0]]
    link_index = next(
        (
            index for index, header in enumerate(headers)
            if _normalize_header(header) in {"link", "job link", "job url", "url", "linkedin job"}
        ),
        None,
    )
    if link_index is None:
        return 0

    retained = [records[0]]
    seen_links: set[str] = set()
    removed = 0
    for record in records[1:]:
        link = str(record[link_index].strip()) if len(record) > link_index else ""
        if link:
            if link in seen_links:
                removed += 1
                continue
            seen_links.add(link)
        retained.append(record)

    if removed:
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8-sig",
                newline="",
                prefix=".jobs-",
                suffix=".csv",
                dir=csv_path.parent,
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                writer = csv.writer(temporary, lineterminator="\n")
                writer.writerows(retained)
            os.replace(temporary_path, csv_path)
        except PermissionError as exc:
            raise WorkbookBusy(
                "Could not save Jobs.csv. Close it in Excel or other applications, then retry."
            ) from exc
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()
    return removed


def _json_value(value: object) -> object:
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _safe_http_url(value: object) -> str | None:
    target = str(value or "").strip()
    if target.lower().startswith("microsoft-edge:"):
        target = target[len("microsoft-edge:"):]
    if target.lower().startswith("www."):
        target = "https://" + target
    parsed = urlsplit(target)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return None
    if parsed.username or parsed.password:
        return None
    return target


def _date_value(value: object) -> dt.date | None:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return dt.datetime.fromisoformat(text.replace("Z", "+00:00")).date()
        except ValueError:
            try:
                return dt.date.fromisoformat(text)
            except ValueError:
                for date_format in ("%d/%m/%Y", "%m/%d/%Y", "%d-%b-%Y"):
                    try:
                        return dt.datetime.strptime(text, date_format).date()
                    except ValueError:
                        continue
    return None


def _numeric_value(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip().replace("%", "")
        try:
            return float(text)
        except ValueError:
            return None
    return None


def _field_index(headers: list[str], names: set[str]) -> int | None:
    for index, header in enumerate(headers):
        if _normalize_header(header) in names:
            return index
    return None


def _row_id(excel_row: int, values: dict[str, object], headers: list[str]) -> str:
    fields = {
        "url": {"linkedin job", "job link", "job url", "url", "link"},
        "date": {"date", "when", "applied date"},
        "title": {"job title", "title", "position"},
        "company": {"company", "employer"},
        "status": {"status", "application status"},
    }
    identity: list[object] = [excel_row]
    for aliases in fields.values():
        header = next((name for name in headers if _normalize_header(name) in aliases), "")
        identity.append(_json_value(values.get(header)))
    content = json.dumps(identity, ensure_ascii=True, separators=(",", ":"))
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()[:20]
    return f"{excel_row}:{digest}"


def _duplicate_flags(records: list[dict[str, object]], headers: list[str]) -> None:
    url_index = _field_index(headers, {"linkedin job", "job link", "job url", "url", "link"})
    title_index = _field_index(headers, {"job title", "title", "position"})
    company_index = _field_index(headers, {"company", "employer"})
    duplicate_index = _field_index(headers, {"duplicate", "duplicate job", "duplicate jobs"})
    if duplicate_index is None:
        return

    url_counts: Counter[str] = Counter()
    title_company_counts: Counter[tuple[str, str]] = Counter()
    for record in records:
        raw = record["_raw"]
        if url_index is not None:
            url = str(raw[url_index] or "").strip().casefold()
            if url and url not in {"n/a", "-"}:
                url_counts[url] += 1
        if title_index is not None and company_index is not None:
            title = str(raw[title_index] or "").strip().casefold()
            company = str(raw[company_index] or "").strip().casefold()
            if title and company and title not in {"n/a", "-"} and company not in {"n/a", "-"}:
                title_company_counts[(title, company)] += 1

    duplicate_header = headers[duplicate_index]
    for record in records:
        raw = record["_raw"]
        duplicate = False
        if url_index is not None:
            url = str(raw[url_index] or "").strip().casefold()
            duplicate = duplicate or bool(url and url not in {"n/a", "-"} and url_counts[url] > 1)
        if title_index is not None and company_index is not None:
            title = str(raw[title_index] or "").strip().casefold()
            company = str(raw[company_index] or "").strip().casefold()
            pair = (title, company)
            duplicate = duplicate or bool(
                title and company and title not in {"n/a", "-"}
                and company not in {"n/a", "-"} and title_company_counts[pair] > 1
            )
        has_identity = any(
            str(raw[index] or "").strip().casefold() not in {"", "n/a", "-"}
            for index in (url_index, title_index, company_index)
            if index is not None
        )
        record["values"][duplicate_header] = "Duplicate" if duplicate else "Unique" if has_identity else ""


class CSVApplicationData:
    """Read-only, cached view of the searched-jobs CSV file."""

    def __init__(self, path: Path = ROOT / "data" / "Jobs.csv"):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._cached_version: str | None = None
        self._cached_snapshot: dict[str, object] | None = None

    def _version(self) -> str:
        try:
            stat = self.path.stat()
        except FileNotFoundError as exc:
            raise DashboardWorkbookError(
                f"Jobs CSV not found at {self.path}"
            ) from exc
        return f"{stat.st_mtime_ns}:{stat.st_size}"

    def _read_snapshot(self, version: str) -> dict[str, object]:
        with self.path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)
            if not reader.fieldnames:
                raise DashboardWorkbookError("The jobs CSV has no header row.")

            headers = [str(header).strip() for header in reader.fieldnames if header is not None]
            headers = [
                header for header in headers
                if header and _normalize_header(header) not in {"no", "number", "sl"}
            ]
            if not headers:
                raise DashboardWorkbookError("The jobs CSV has no header row.")

            link_header = next(
                (header for header in headers if _normalize_header(header) in {
                    "link", "job link", "job url", "url"
                }),
                None,
            )
            status_header = next(
                (header for header in headers if _normalize_header(header) in {
                    "status", "application status"
                }),
                None,
            )
            records: list[dict[str, object]] = []
            for csv_row, raw in enumerate(reader, start=2):
                raw_values = {
                    str(key).strip(): value
                    for key, value in raw.items()
                    if key is not None
                }
                values = {
                    header: str(raw_values.get(header, "") or "").strip()
                    for header in headers
                }
                if not any(values.values()):
                    continue

                links: dict[str, str] = {}
                if link_header:
                    href = _safe_http_url(values.get(link_header))
                    if href:
                        links[link_header] = href

                identity = json.dumps(
                    [csv_row, *(values.get(header) or "" for header in headers)],
                    ensure_ascii=True,
                    separators=(",", ":"),
                )
                digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:20]
                records.append({
                    "id": f"csv:{csv_row}:{digest}",
                    "excel_row": csv_row,
                    "values": values,
                    "links": links,
                })

        statuses = list(STATUS_OPTIONS)
        updated = dt.datetime.fromtimestamp(
            self.path.stat().st_mtime, tz=dt.timezone.utc
        ).astimezone().isoformat(timespec="seconds")
        return {
            "version": version,
            "lastUpdated": updated,
            "headers": headers,
            "statuses": statuses,
            "statusHeader": status_header,
            "rows": records,
        }

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            deduplicate_jobs_csv(self.path)
            for _ in range(2):
                version = self._version()
                if self._cached_version == version and self._cached_snapshot is not None:
                    return self._cached_snapshot
                snapshot = self._read_snapshot(version)
                if self._version() == version:
                    self._cached_version = version
                    self._cached_snapshot = snapshot
                    return snapshot
            raise DashboardWorkbookError("The jobs CSV changed while it was being read. Refresh and retry.")

    def delete_row(self, row_id: str, expected_version: str) -> dict[str, object]:
        with self._lock:
            current_version = self._version()
            if current_version != expected_version:
                raise WorkbookConflict("The CSV changed. Refresh the page before deleting this job.")

            snapshot = self.snapshot()
            target = next(
                (row for row in snapshot["rows"] if row["id"] == row_id),
                None,
            )
            if target is None:
                raise WorkbookConflict("This job is no longer available. Refresh and retry.")

            excel_row = int(target["excel_row"])
            if excel_row < 2:
                raise WorkbookConflict("This job is no longer available. Refresh and retry.")

            temporary_path: Path | None = None
            try:
                with self.path.open("r", encoding="utf-8-sig", newline="") as source:
                    records = list(csv.reader(source))
                if excel_row > len(records):
                    raise WorkbookConflict("This job is no longer available. Refresh and retry.")

                with tempfile.NamedTemporaryFile(
                    mode="w",
                    encoding="utf-8-sig",
                    newline="",
                    prefix=".jobs-",
                    suffix=".csv",
                    dir=self.path.parent,
                    delete=False,
                ) as temporary:
                    temporary_path = Path(temporary.name)
                    writer = csv.writer(temporary, lineterminator="\n")
                    writer.writerows(
                        record for index, record in enumerate(records)
                        if index != excel_row - 1
                    )

                os.replace(temporary_path, self.path)
            except PermissionError as exc:
                raise WorkbookBusy(
                    "Could not save Jobs.csv. Close it in Excel or other applications, then retry."
                ) from exc
            finally:
                if temporary_path is not None and temporary_path.exists():
                    temporary_path.unlink()

            self._cached_version = None
            self._cached_snapshot = None
            updated = self.snapshot()
            return {"ok": True, "deleted": 1, "version": updated["version"]}

    def list_applications(
        self,
        search: str = "",
        status_filter: str = "ALL",
        page: int = 1,
        page_size: int = 50,
        sort_by: str = "No",
        sort_dir: str = "asc",
    ) -> dict[str, object]:
        snapshot = self.snapshot()
        rows = list(snapshot["rows"])

        query = search.strip().casefold()
        if query:
            rows = [
                row for row in rows
                if query in " ".join(str(value or "") for value in row["values"].values()).casefold()
            ]

        filter_value = status_filter.strip().casefold()
        status_header = snapshot["statusHeader"]
        if filter_value and filter_value != "all" and status_header:
            rows = [
                row for row in rows
                if str(row["values"].get(status_header) or "").strip().casefold() == filter_value
            ]

        headers = snapshot["headers"]
        sort_header = next(
            (header for header in headers if header.casefold() == sort_by.casefold()),
            None,
        )
        if sort_header:
            rows.sort(
                key=lambda row: (
                    row["values"].get(sort_header) is None,
                    str(row["values"].get(sort_header) or "").casefold(),
                ),
                reverse=sort_dir.lower() == "desc",
            )

        total = len(rows)
        page_size = min(max(page_size, 1), 10000)
        total_pages = (total + page_size - 1) // page_size if total else 0
        page = min(max(page, 1), max(total_pages, 1))
        start = (page - 1) * page_size
        return {
            "headers": headers,
            "statuses": snapshot["statuses"],
            "rows": rows[start:start + page_size],
            "total": total,
            "page": page,
            "pageSize": page_size,
            "totalPages": total_pages,
            "version": snapshot["version"],
        }


class ApplicationWorkbook:
    """Cached view and guarded status updates for the fixed applications workbook."""

    def __init__(self, path: Path = WORKBOOK_PATH):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._cached_version: str | None = None
        self._cached_snapshot: dict[str, object] | None = None

    def _version(self) -> str:
        try:
            stat = self.path.stat()
        except FileNotFoundError as exc:
            raise DashboardWorkbookError(
                f"Application workbook not found at {self.path}"
            ) from exc
        return f"{stat.st_mtime_ns}:{stat.st_size}"

    def _read_snapshot(self, version: str) -> dict[str, object]:
        workbook = load_workbook(
            self.path,
            data_only=True,
            keep_vba=False,
            keep_links=False,
            read_only=False,
        )
        try:
            if "Applications" not in workbook.sheetnames:
                raise DashboardWorkbookError("The workbook has no Applications worksheet.")
            worksheet = workbook["Applications"]
            headers = [
                str(cell.value).strip() if cell.value is not None else ""
                for cell in worksheet[1]
            ]
            while headers and not headers[-1]:
                headers.pop()
            if not headers:
                raise DashboardWorkbookError("The Applications worksheet has no header row.")

            url_index = _field_index(headers, {"linkedin job", "job link", "job url", "url", "link"})
            records: list[dict[str, object]] = []
            for excel_row in range(2, worksheet.max_row + 1):
                cells = [worksheet.cell(excel_row, column) for column in range(1, len(headers) + 1)]
                raw_values = [cell.value for cell in cells]
                if all(value in (None, "") for value in raw_values):
                    continue
                values = {
                    header: _json_value(raw_values[index])
                    for index, header in enumerate(headers)
                }
                links = {}
                if url_index is not None:
                    link_target = cells[url_index].hyperlink
                    href = _safe_http_url(
                        (link_target.target or link_target.location)
                        if link_target else raw_values[url_index]
                    )
                    if href:
                        links[headers[url_index]] = href
                raw_dict = dict(zip(headers, raw_values))
                record = {
                    "id": _row_id(excel_row, raw_dict, headers),
                    "excel_row": excel_row,
                    "values": values,
                    "links": links,
                    "_raw": raw_values,
                }
                records.append(record)

            _duplicate_flags(records, headers)
            for record in records:
                record.pop("_raw", None)
            statuses = list(STATUS_OPTIONS)
            status_col = _field_index(headers, {"status", "application status"})

            updated = dt.datetime.fromtimestamp(
                self.path.stat().st_mtime, tz=dt.timezone.utc
            ).astimezone().isoformat(timespec="seconds")
            return {
                "version": version,
                "lastUpdated": updated,
                "headers": headers,
                "statuses": statuses,
                "statusHeader": headers[status_col] if status_col is not None else None,
                "rows": records,
            }
        finally:
            workbook.close()

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            for _ in range(2):
                version = self._version()
                if self._cached_version == version and self._cached_snapshot is not None:
                    return self._cached_snapshot
                snapshot = self._read_snapshot(version)
                if self._version() == version:
                    self._cached_version = version
                    self._cached_snapshot = snapshot
                    return snapshot
            raise WorkbookConflict("The workbook changed while it was being read. Refresh and retry.")

    def list_applications(
        self,
        search: str = "",
        status_filter: str = "ALL",
        page: int = 1,
        page_size: int = 50,
        sort_by: str = "Date",
        sort_dir: str = "desc",
    ) -> dict[str, object]:
        snapshot = self.snapshot()
        rows = list(snapshot["rows"])

        query = search.strip().casefold()
        filter_value = status_filter.strip().casefold()
        if query:
            rows = [
                row for row in rows
                if query in " ".join(str(value or "") for value in row["values"].values()).casefold()
            ]
        if filter_value and filter_value != "all":
            if filter_value == "pending":
                accepted = PENDING_STATUSES
            elif filter_value == "error":
                accepted = ERROR_STATUSES
            elif filter_value == "excluded":
                accepted = EXCLUDED_STATUSES
            elif filter_value == "other":
                accepted = set()
            else:
                accepted = {filter_value}
            status_header = snapshot["statusHeader"]
            if filter_value == "other":
                rows = [
                    row for row in rows
                    if str(row["values"].get(status_header) or "").strip().casefold()
                    not in {"applied", *PENDING_STATUSES, *ERROR_STATUSES, *EXCLUDED_STATUSES}
                ]
            else:
                rows = [
                    row for row in rows
                    if str(row["values"].get(status_header) or "").strip().casefold() in accepted
                ]

        headers = snapshot["headers"]
        sort_header = next(
            (header for header in headers if header.casefold() == sort_by.casefold()),
            None,
        )
        if sort_header:
            rows.sort(
                key=lambda row: (
                    row["values"].get(sort_header) is None,
                    str(row["values"].get(sort_header) or "").casefold(),
                ),
                reverse=sort_dir.lower() == "desc",
            )

        total = len(rows)
        page_size = min(max(page_size, 1), 10000)
        total_pages = (total + page_size - 1) // page_size
        page = min(max(page, 1), max(total_pages, 1))
        start = (page - 1) * page_size
        return {
            "headers": headers,
            "statuses": snapshot["statuses"],
            "rows": rows[start:start + page_size],
            "total": total,
            "page": page,
            "pageSize": page_size,
            "totalPages": total_pages,
            "version": snapshot["version"],
        }

    def dashboard(self) -> dict[str, object]:
        snapshot = self.snapshot()
        rows = snapshot["rows"]
        headers = snapshot["headers"]
        date_index = _field_index(headers, {"date", "when", "applied date"})
        status_index = _field_index(headers, {"status", "application status"})
        score_index = _field_index(headers, {"ats score", "score"})
        fit_index = _field_index(headers, {"fit", "fit score"})
        date_header = headers[date_index] if date_index is not None else ""
        status_header = headers[status_index] if status_index is not None else ""
        score_header = headers[score_index] if score_index is not None else ""
        fit_header = headers[fit_index] if fit_index is not None else ""

        status_counts: Counter[str] = Counter()
        daily_counts: Counter[dt.date] = Counter()
        applied_daily: Counter[dt.date] = Counter()
        fit_counts = Counter()
        score_values = []
        parsed_rows = []
        for row in rows:
            values = row["values"]
            status = str(values.get(status_header) or "").strip()
            status_counts[status] += 1
            day = _date_value(values.get(date_header))
            parsed_rows.append((row, day))
            if day:
                daily_counts[day] += 1
                if status.casefold() == "applied":
                    applied_daily[day] += 1
            score = _numeric_value(values.get(score_header))
            if score is not None:
                score_values.append(score)
            fit = _numeric_value(values.get(fit_header))
            if fit is not None:
                fit_counts["Strong Fit (75+)"] += fit >= 75
                fit_counts["Good Fit (50-74)"] += 50 <= fit < 75
                fit_counts["Low Fit (<50)"] += fit < 50

        today = dt.date.today()
        monday = today - dt.timedelta(days=today.weekday())
        month_start = today.replace(day=1)
        applied_today = sum(
            1 for row, day in parsed_rows
            if day == today and str(row["values"].get(status_header) or "").strip().casefold() == "applied"
        )
        applied_week = sum(
            1 for row, day in parsed_rows
            if day is not None and monday <= day <= today
            and str(row["values"].get(status_header) or "").strip().casefold() == "applied"
        )
        applied_month = sum(
            1 for row, day in parsed_rows
            if day is not None and month_start <= day <= today
            and str(row["values"].get(status_header) or "").strip().casefold() == "applied"
        )
        applied_count = sum(count for status, count in status_counts.items() if status.casefold() == "applied")
        pending_count = sum(
            count for status, count in status_counts.items()
            if status.strip().casefold() in PENDING_STATUSES
        )
        error_count = sum(
            count for status, count in status_counts.items()
            if status.strip().casefold() in ERROR_STATUSES
        )
        excluded_count = sum(
            count for status, count in status_counts.items()
            if status.strip().casefold() in EXCLUDED_STATUSES
        )
        manual_count = sum(
            count for status, count in status_counts.items()
            if status.strip().casefold() == "apply manually"
        )
        summary = {
            "total": len(rows),
            "appliedToday": applied_today,
            "appliedThisWeek": applied_week,
            "appliedThisMonth": applied_month,
            "averageAts": round(sum(score_values) / len(score_values), 1) if score_values else None,
            "applied": applied_count,
            "pending": pending_count,
            "applyManually": manual_count,
            "errors": error_count,
            "excluded": excluded_count,
            "activePipeline": applied_count + pending_count,
        }

        status_groups = {
            "Applied": 0,
            "Pending": 0,
            "Error": 0,
            "Excluded": 0,
            "Other": 0,
        }
        for status, count in status_counts.items():
            lowered = status.strip().casefold()
            group = (
                "Applied" if lowered == "applied"
                else "Pending" if lowered in PENDING_STATUSES
                else "Error" if lowered in ERROR_STATUSES
                else "Excluded" if lowered in EXCLUDED_STATUSES
                else "Other"
            )
            status_groups[group] += count
        status_mix = [
            {"status": status, "count": count, "color": STATUS_COLORS[status]}
            for status, count in status_groups.items()
        ]

        daily_velocity = []
        for offset in range(6, -1, -1):
            day = today - dt.timedelta(days=offset)
            daily_velocity.append({
                "date": day.isoformat(),
                "label": day.strftime("%a"),
                "total": daily_counts[day],
                "applied": applied_daily[day],
            })

        fit_total = sum(fit_counts.values())
        fit_tiers = [
            {
                "label": label,
                "count": fit_counts[label],
                "percent": round(fit_counts[label] / fit_total * 100) if fit_total else 0,
            }
            for label in ("Strong Fit (75+)", "Good Fit (50-74)", "Low Fit (<50)")
        ]
        parsed_rows.sort(key=lambda pair: pair[1] or dt.date.min, reverse=True)
        return {
            "summary": summary,
            "dailyVelocity": daily_velocity,
            "statusMix": status_mix,
            "fitTiers": fit_tiers,
            "recent": [row for row, _ in parsed_rows[:8]],
            "lastUpdated": snapshot["lastUpdated"],
            "version": snapshot["version"],
            "statuses": list(STATUS_OPTIONS),
        }

    def update_status(self, row_id: str, status: str, expected_version: str) -> str:
        with self._lock:
            current_version = self._version()
            if current_version != expected_version:
                raise WorkbookConflict("The workbook changed. Refresh the page before updating this job.")
            snapshot = self.snapshot()
            allowed = {value.casefold() for value in snapshot["statuses"]}
            if status.casefold() not in allowed:
                raise InvalidStatus(f"Unsupported status: {status}")
            try:
                excel_row_text, _ = row_id.split(":", 1)
                excel_row = int(excel_row_text)
            except (ValueError, AttributeError) as exc:
                raise WorkbookConflict("The selected job is no longer available. Refresh and retry.") from exc
            if excel_row < 2:
                raise WorkbookConflict("The selected job is no longer available. Refresh and retry.")

            workbook = load_workbook(self.path, keep_vba=True, data_only=False, keep_links=True)
            temporary_path: Path | None = None
            try:
                if "Applications" not in workbook.sheetnames:
                    raise DashboardWorkbookError("The workbook has no Applications worksheet.")
                worksheet = workbook["Applications"]
                headers = [
                    str(cell.value).strip() if cell.value is not None else ""
                    for cell in worksheet[1]
                ]
                status_index = _field_index(headers, {"status", "application status"})
                if status_index is None or excel_row > worksheet.max_row:
                    raise WorkbookConflict("The selected job is no longer available. Refresh and retry.")
                raw_values = [
                    worksheet.cell(excel_row, column).value
                    for column in range(1, len(headers) + 1)
                ]
                values = dict(zip(headers, raw_values))
                if _row_id(excel_row, values, headers) != row_id:
                    raise WorkbookConflict("This job changed in Excel. Refresh before updating it.")
                worksheet.cell(excel_row, status_index + 1).value = status

                with tempfile.NamedTemporaryFile(
                    prefix=".applications-",
                    suffix=".xlsm",
                    dir=self.path.parent,
                    delete=False,
                ) as temporary:
                    temporary_path = Path(temporary.name)
                workbook.save(temporary_path)
                workbook.close()
                if self._version() != expected_version:
                    raise WorkbookConflict("The workbook changed during the update. Refresh and retry.")
                try:
                    os.replace(temporary_path, self.path)
                except PermissionError as exc:
                    raise WorkbookBusy(
                        "Could not save applications.xlsm. Close it in Excel, then retry."
                    ) from exc
                self._cached_version = None
                self._cached_snapshot = None
                return self.snapshot()["version"]
            finally:
                try:
                    workbook.close()
                finally:
                    if temporary_path is not None and temporary_path.exists():
                        temporary_path.unlink()

    def delete_na_resume_rows(self) -> dict[str, object]:
        with self._lock:
            workbook = load_workbook(self.path, keep_vba=True, data_only=False, keep_links=True)
            temporary_path: Path | None = None
            try:
                if "Applications" not in workbook.sheetnames:
                    raise DashboardWorkbookError("The workbook has no Applications worksheet.")
                worksheet = workbook["Applications"]
                headers = [
                    str(cell.value).strip() if cell.value is not None else ""
                    for cell in worksheet[1]
                ]
                resume_index = _field_index(headers, {"resume pdf", "resume", "cv"})
                if resume_index is None:
                    raise DashboardWorkbookError(
                        "The Applications worksheet has no Resume PDF column."
                    )

                deleted = 0
                for excel_row in range(worksheet.max_row, 1, -1):
                    value = worksheet.cell(excel_row, resume_index + 1).value
                    if isinstance(value, str) and value.strip().casefold() == "n/a":
                        worksheet.delete_rows(excel_row, 1)
                        deleted += 1

                if deleted == 0:
                    return {"ok": True, "deleted": 0, "version": self._version()}

                with tempfile.NamedTemporaryFile(
                    prefix=".applications-",
                    suffix=".xlsm",
                    dir=self.path.parent,
                    delete=False,
                ) as temporary:
                    temporary_path = Path(temporary.name)
                workbook.save(temporary_path)
                workbook.close()
                try:
                    os.replace(temporary_path, self.path)
                except PermissionError as exc:
                    raise WorkbookBusy(
                        "Could not save applications.xlsm. Close it in Excel, then retry."
                    ) from exc
                self._cached_version = None
                self._cached_snapshot = None
                return {"ok": True, "deleted": deleted, "version": self.snapshot()["version"]}
            finally:
                try:
                    workbook.close()
                finally:
                    if temporary_path is not None and temporary_path.exists():
                        temporary_path.unlink()

    def resume_file(self, row_id: str) -> Path:
        snapshot = self.snapshot()
        row = next((item for item in snapshot["rows"] if item["id"] == row_id), None)
        if row is None:
            raise WorkbookConflict("This job is no longer available. Refresh the page.")
        resume_header = next(
            (header for header in snapshot["headers"] if _normalize_header(header) in {"resume pdf", "resume", "cv"}),
            None,
        )
        if not resume_header:
            raise FileNotFoundError("The workbook has no resume column.")
        value = row["values"].get(resume_header)
        candidate = Path(str(value or "")).expanduser()
        if not candidate.is_absolute():
            candidate = ROOT / candidate
        resolved = candidate.resolve()
        allowed_roots = (ROOT / "data", ROOT / "settings", ROOT / "output")
        if resolved.suffix.casefold() != ".pdf" or not any(
            resolved == root.resolve() or root.resolve() in resolved.parents
            for root in allowed_roots
        ):
            raise FileNotFoundError("This resume file is outside the dashboard's allowed folders.")
        if not resolved.is_file():
            raise FileNotFoundError("The resume PDF is no longer available.")
        return resolved
