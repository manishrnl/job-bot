import json
import csv
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from openpyxl import Workbook, load_workbook

from jobbot.dashboard_data import ApplicationWorkbook, CSVApplicationData
from jobbot.web import DashboardHTTPServer, DashboardRequestHandler


class TestDashboardHTTP(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workbook_path = Path(self.temp.name) / "applications.xlsm"
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "Applications"
        worksheet.append(["LinkedIn job", "Status", "Date", "Job title"])
        worksheet.append([
            "https://www.linkedin.com/jobs/view/101/",
            "Apply Manually",
            "2026-01-02",
            "Backend Engineer",
        ])
        workbook.save(self.workbook_path)
        workbook.close()

        service = ApplicationWorkbook(self.workbook_path)
        csv_path = Path(self.temp.name) / "Jobs.csv"
        self.csv_path = csv_path
        with csv_path.open("w", encoding="utf-8-sig", newline="") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(["No", "Link", "Role", "Company", "Status"])
            writer.writerow([
                "1",
                "https://example.com/jobs/101",
                "Backend Engineer",
                "Acme",
                "Open",
            ])
        csv_service = CSVApplicationData(csv_path)
        handler = type(
            "TestDashboardRequestHandler",
            (DashboardRequestHandler,),
            {"service": service, "csv_service": csv_service},
        )
        self.server = DashboardHTTPServer(("127.0.0.1", 0), handler)
        self.addCleanup(self.server.server_close)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.thread.join, 1)
        self.addCleanup(self.server.shutdown)
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def test_api_reads_and_local_status_update_persist(self):
        with urlopen(f"{self.base_url}/api/health") as response:
            health = json.load(response)
        self.assertEqual(health["total"], 1)

        with urlopen(f"{self.base_url}/api/applications") as response:
            applications = json.load(response)
        row = applications["rows"][0]
        request = Request(
            f"{self.base_url}/api/applications/status",
            data=json.dumps({
                "id": row["id"],
                "status": "Applied",
                "version": applications["version"],
            }).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Origin": self.base_url,
            },
            method="PATCH",
        )
        with urlopen(request) as response:
            result = json.load(response)
        self.assertTrue(result["ok"])

        workbook = load_workbook(self.workbook_path, data_only=False)
        self.assertEqual(workbook["Applications"]["B2"].value, "Applied")
        workbook.close()

    def test_api_reads_jobs_csv(self):
        with urlopen(f"{self.base_url}/api/csv-applications") as response:
            applications = json.load(response)

        self.assertEqual(applications["total"], 1)
        self.assertEqual(applications["headers"][0], "Link")
        self.assertEqual(applications["statuses"], ["Open"])
        self.assertEqual(applications["rows"][0]["values"]["Role"], "Backend Engineer")
        self.assertEqual(
            applications["rows"][0]["links"]["Link"],
            "https://example.com/jobs/101",
        )

    def test_duplicate_links_are_removed_from_csv_and_page(self):
        with self.csv_path.open("a", encoding="utf-8-sig", newline="") as csv_file:
            csv_file.write(
                '2,https://example.com/jobs/101,Other Role,Other Company,Closed\n'
                '3,https://example.com/jobs/202,Analyst,ExampleCo,Open\n'
            )

        with urlopen(f"{self.base_url}/api/csv-applications") as response:
            applications = json.load(response)

        self.assertEqual(applications["total"], 2)
        with self.csv_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            rows = list(csv.reader(csv_file))
        links = [row[1] for row in rows[1:] if len(row) > 1]
        self.assertEqual(len(links), len(set(links)))

    def test_api_applications_keeps_rows_with_na_resume(self):
        workbook = load_workbook(self.workbook_path)
        worksheet = workbook["Applications"]
        worksheet["E1"] = "Resume PDF"
        worksheet["E2"] = "resumes/101.pdf"
        worksheet.append([
            "https://www.linkedin.com/jobs/view/202/",
            "Applied",
            "2026-01-03",
            "QA Engineer",
            "N/A",
        ])
        workbook.save(self.workbook_path)
        workbook.close()

        with urlopen(f"{self.base_url}/api/applications") as response:
            applications = json.load(response)

        self.assertEqual(applications["total"], 2)
        self.assertEqual(len(applications["rows"]), 2)
        na_rows = [
            row for row in applications["rows"]
            if row["values"]["Resume PDF"] == "N/A"
        ]
        self.assertEqual(len(na_rows), 1)

    def test_delete_csv_row_persist(self):
        with urlopen(f"{self.base_url}/api/csv-applications") as response:
            applications = json.load(response)
        row = applications["rows"][0]

        request = Request(
            f"{self.base_url}/api/csv-applications/row/delete",
            data=json.dumps({
                "id": row["id"],
                "version": applications["version"],
            }).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Origin": self.base_url,
            },
            method="POST",
        )
        with urlopen(request) as response:
            result = json.load(response)

        self.assertTrue(result["ok"])
        self.assertEqual(result["deleted"], 1)
        with urlopen(f"{self.base_url}/api/csv-applications") as response:
            updated = json.load(response)
        self.assertEqual(updated["total"], 0)

    def test_delete_na_resume_rows_persist(self):
        workbook = load_workbook(self.workbook_path)
        worksheet = workbook["Applications"]
        worksheet["E1"] = "Resume PDF"
        worksheet["E2"] = "N/A"
        worksheet.append([
            "https://www.linkedin.com/jobs/view/303/",
            "Applied",
            "2026-01-04",
            "Data Engineer",
            "resumes/303.pdf",
        ])
        workbook.save(self.workbook_path)
        workbook.close()

        request = Request(
            f"{self.base_url}/api/delete-na-resume-column",
            data=b"",
            headers={"Origin": self.base_url},
            method="POST",
        )
        with urlopen(request) as response:
            result = json.load(response)

        self.assertTrue(result["ok"])
        self.assertEqual(result["deleted"], 1)
        workbook = load_workbook(self.workbook_path, data_only=False)
        worksheet = workbook["Applications"]
        self.assertEqual(worksheet.max_row, 2)
        self.assertEqual(worksheet["E2"].value, "resumes/303.pdf")
        workbook.close()

    def test_status_update_rejects_non_local_origin(self):
        request = Request(
            f"{self.base_url}/api/applications/status",
            data=b"{}",
            headers={
                "Content-Type": "application/json",
                "Origin": "http://example.com",
            },
            method="PATCH",
        )
        with self.assertRaises(HTTPError) as error:
            urlopen(request)
        error.exception.close()
        self.assertEqual(error.exception.code, 403)


if __name__ == "__main__":
    unittest.main()
