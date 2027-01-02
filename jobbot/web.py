"""Local HTTP API and static-file server for the React application dashboard."""
from __future__ import annotations

import json
import logging
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from .dashboard_data import (
    ApplicationWorkbook,
    CSVApplicationData,
    DashboardWorkbookError,
    InvalidStatus,
    STATUS_OPTIONS,
    WorkbookBusy,
    WorkbookConflict,
)

ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIST = ROOT / "frontend-react-web-pages" / "dist"
LOGGER = logging.getLogger("jobbot.dashboard")
SERVICE = ApplicationWorkbook()
CSV_SERVICE = CSVApplicationData()
CSV_PATH = CSV_SERVICE.path


class DashboardHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class DashboardRequestHandler(BaseHTTPRequestHandler):
    server_version = "JobBotDashboard/1.0"
    service = SERVICE
    csv_service = CSV_SERVICE

    def do_GET(self) -> None:
        if not self._is_local_request():
            self._send_json(403, {"error": "Only local browser requests are allowed."})
            return
        request = urlsplit(self.path)
        if request.path.startswith("/api/"):
            self._handle_api_get(request.path, parse_qs(request.query))
            return
        self._serve_frontend(request.path)

    def do_PATCH(self) -> None:
        if not self._is_local_request(check_origin=True):
            self._send_json(403, {"error": "Status updates are restricted to the local dashboard."})
            return
        if urlsplit(self.path).path != "/api/applications/status":
            self._send_json(404, {"error": "API route not found."})
            return
        try:
            body = self._read_json()
            row_id = body.get("id")
            status = body.get("status")
            version = body.get("version")
            if not all(isinstance(value, str) and value for value in (row_id, status, version)):
                self._send_json(400, {"error": "The job, status, and workbook version are required."})
                return
            updated_version = self.service.update_status(row_id, status, version)
            self._send_json(200, {"ok": True, "version": updated_version})
        except WorkbookConflict as exc:
            self._send_json(409, {"error": str(exc)})
        except WorkbookBusy as exc:
            self._send_json(423, {"error": str(exc)})
        except InvalidStatus as exc:
            self._send_json(400, {"error": str(exc)})
        except DashboardWorkbookError as exc:
            self._send_json(503, {"error": str(exc)})
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json(400, {"error": str(exc) or "Invalid JSON request."})
        except Exception:
            LOGGER.exception("Unexpected dashboard status update failure")
            self._send_json(500, {"error": "Could not update applications.xlsm."})

    def do_POST(self) -> None:
        if not self._is_local_request(check_origin=True):
            self._send_json(403, {"error": "Workbook updates are restricted to the local dashboard."})
            return
        request_path = urlsplit(self.path).path
        if request_path == "/api/csv-applications/row/delete":
            try:
                body = self._read_json()
                row_id = body.get("id")
                version = body.get("version")
                if not all(isinstance(value, str) and value for value in (row_id, version)):
                    self._send_json(400, {"error": "The job and CSV version are required."})
                    return
                result = self.csv_service.delete_row(row_id, version)
                self._send_json(200, result)
            except WorkbookConflict as exc:
                self._send_json(409, {"error": str(exc)})
            except WorkbookBusy as exc:
                self._send_json(423, {"error": str(exc)})
            except DashboardWorkbookError as exc:
                self._send_json(503, {"error": str(exc)})
            except (ValueError, json.JSONDecodeError) as exc:
                self._send_json(400, {"error": str(exc) or "Invalid JSON request."})
            except Exception:
                LOGGER.exception("Unexpected CSV row deletion failure")
                self._send_json(500, {"error": "Could not delete the CSV row."})
            return
        if request_path != "/api/delete-na-resume-column":
            self._send_json(404, {"error": "API route not found."})
            return
        try:
            result = self.service.delete_na_resume_rows()
            self._send_json(200, result)
        except WorkbookBusy as exc:
            self._send_json(423, {"error": str(exc)})
        except DashboardWorkbookError as exc:
            self._send_json(503, {"error": str(exc)})
        except Exception:
            LOGGER.exception("Unexpected N/A resume cleanup failure")
            self._send_json(500, {"error": "Could not delete N/A resume rows."})

    def _handle_api_get(self, path: str, query: dict[str, list[str]]) -> None:
        try:
            if path == "/api/health":
                snapshot = self.service.snapshot()
                self._send_json(200, {
                    "ok": True,
                    "total": len(snapshot["rows"]),
                    "lastUpdated": snapshot["lastUpdated"],
                    "version": snapshot["version"],
                    "statuses": list(STATUS_OPTIONS),
                })
                return
            if path == "/api/dashboard":
                self._send_json(200, self.service.dashboard())
                return
            if path == "/api/applications":
                page = self._query_int(query, "page", 1)
                page_size = self._query_int(query, "page_size", 50)
                result = self.service.list_applications(
                    search=self._query_value(query, "search"),
                    status_filter=self._query_value(query, "filter", "ALL"),
                    page=page,
                    page_size=page_size,
                    sort_by=self._query_value(query, "sort", "Date"),
                    sort_dir=self._query_value(query, "direction", "desc"),
                )
                self._send_json(200, result)
                return
            if path == "/api/csv-applications":
                page = self._query_int(query, "page", 1)
                page_size = self._query_int(query, "page_size", 50)
                result = self.csv_service.list_applications(
                    search=self._query_value(query, "search"),
                    status_filter=self._query_value(query, "filter", "ALL"),
                    page=page,
                    page_size=page_size,
                    sort_by=self._query_value(query, "sort", "No"),
                    sort_dir=self._query_value(query, "direction", "asc"),
                )
                self._send_json(200, result)
                return
            if path == "/api/resume":
                row_id = self._query_value(query, "id")
                if not row_id:
                    self._send_json(400, {"error": "A job id is required."})
                    return
                resume = self.service.resume_file(row_id)
                self._send_pdf(resume)
                return
            self._send_json(404, {"error": "API route not found."})
        except FileNotFoundError as exc:
            self._send_json(404, {"error": str(exc)})
        except WorkbookConflict as exc:
            self._send_json(409, {"error": str(exc)})
        except DashboardWorkbookError as exc:
            self._send_json(503, {"error": str(exc)})
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
        except Exception:
            LOGGER.exception("Unexpected dashboard read failure")
            self._send_json(500, {"error": "Could not read applications.xlsm."})

    @staticmethod
    def _query_value(query: dict[str, list[str]], name: str, default: str = "") -> str:
        return query.get(name, [default])[0].strip()

    @classmethod
    def _query_int(cls, query: dict[str, list[str]], name: str, default: int) -> int:
        value = cls._query_value(query, name, str(default))
        try:
            return int(value)
        except ValueError as exc:
            raise ValueError(f"{name} must be an integer.") from exc

    def _read_json(self) -> dict[str, object]:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid content length.") from exc
        if content_length <= 0 or content_length > 8192:
            raise ValueError("Invalid request body size.")
        payload = json.loads(self.rfile.read(content_length))
        if not isinstance(payload, dict):
            raise ValueError("Expected a JSON object.")
        return payload

    def _is_local_request(self, check_origin: bool = False) -> bool:
        host = self.headers.get("Host", "").split(":", 1)[0].strip("[]").lower()
        if host not in {"127.0.0.1", "localhost", "::1"}:
            return False
        if not check_origin:
            return True
        origin = self.headers.get("Origin")
        if not origin:
            return False
        try:
            parsed = urlsplit(origin)
            origin_port = parsed.port
        except ValueError:
            return False
        return (
            parsed.scheme == "http"
            and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
            and origin_port in {5173, self.server.server_port}
        )

    def _send_json(self, status: int, payload: object) -> None:
        content = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def _send_pdf(self, path: Path) -> None:
        filename = path.name.replace('"', "")
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Length", str(path.stat().st_size))
        self.send_header("Content-Disposition", f'inline; filename="{filename}"')
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        with path.open("rb") as stream:
            while chunk := stream.read(64 * 1024):
                self.wfile.write(chunk)

    def _serve_frontend(self, request_path: str) -> None:
        root = FRONTEND_DIST.resolve()
        relative = unquote(request_path).lstrip("/") or "index.html"
        requested = (root / relative).resolve()
        try:
            requested.relative_to(root)
        except ValueError:
            self._send_json(403, {"error": "Invalid frontend path."})
            return
        if requested.is_dir():
            requested = requested / "index.html"
        if not requested.is_file() and Path(relative).suffix == "":
            requested = root / "index.html"
        if not requested.is_file():
            self._send_json(
                404,
                {"error": "Frontend build not found. Run npm run build first."},
            )
            return
        content = requested.read_bytes()
        content_type = mimetypes.guess_type(requested.name)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Cache-Control",
            "no-cache" if requested.name == "index.html" else "public, max-age=31536000, immutable",
        )
        self.end_headers()
        self.wfile.write(content)


def main() -> None:
    port = int(os.environ.get("JOBBOT_WEB_PORT", "8765"))
    server = DashboardHTTPServer(("127.0.0.1", port), DashboardRequestHandler)
    LOGGER.info("JobBot dashboard API listening on http://127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOGGER.info("Stopping JobBot dashboard.")
    finally:
        server.server_close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
