import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook, load_workbook

from jobbot.dashboard_data import (
    ApplicationWorkbook,
    InvalidStatus,
    WorkbookConflict,
)


class TestApplicationDashboardData(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "applications.xlsm"
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "Applications"
        worksheet.append([
            "LinkedIn job", "Status", "Resume PDF", "Note", "Date",
            "ATS score", "Fit", "Job title", "Company", "Duplicate job",
        ])
        today = date.today()
        worksheet.append([
            "https://www.linkedin.com/jobs/view/101/", "Applied", "resumes/101.pdf", "Applied today",
            today, 92, 82, "Backend Engineer", "Acme", '=IF(COUNTIF($A:$A,A2)>1,"Duplicate","")',
        ])
        worksheet["A2"].hyperlink = (
            "microsoft-edge:https://www.linkedin.com/jobs/view/101/"
        )
        worksheet.append([
            "https://www.linkedin.com/jobs/view/202/", "Apply Manually", "resumes/202.pdf", "Needs review",
            today, 80, 65, "Platform Engineer", "Beta", '=IF(COUNTIF($A:$A,A3)>1,"Duplicate","")',
        ])
        worksheet.append([
            "https://www.linkedin.com/jobs/view/303/", "Error", "resumes/303.pdf", "Retry",
            today, 70, 40, "QA Engineer", "Gamma", '=IF(COUNTIF($A:$A,A4)>1,"Duplicate","")',
        ])
        worksheet.append([
            "https://www.linkedin.com/jobs/view/404/", "Excluded", "resumes/404.pdf", "Not a fit",
            today - timedelta(days=1), "-", "-", "Senior Engineer", "Delta",
            '=IF(COUNTIF($A:$A,A5)>1,"Duplicate","")',
        ])
        worksheet.append([
            "https://www.linkedin.com/jobs/view/202/", "Draft-Saved", "resumes/202.pdf", "Saved draft",
            today - timedelta(days=2), 88, 75, "Platform Engineer", "Beta",
            '=IF(COUNTIF($A:$A,A6)>1,"Duplicate","")',
        ])
        workbook.save(self.path)
        workbook.close()
        self.service = ApplicationWorkbook(self.path)

    def test_snapshot_and_dashboard_use_workbook_values(self):
        snapshot = self.service.snapshot()
        dashboard = self.service.dashboard()

        self.assertEqual(len(snapshot["rows"]), 5)
        self.assertEqual(len(snapshot["headers"]), 10)
        self.assertEqual(
            snapshot["rows"][0]["links"]["LinkedIn job"],
            "https://www.linkedin.com/jobs/view/101/",
        )
        self.assertEqual(snapshot["rows"][0]["values"]["Duplicate job"], "Unique")
        self.assertEqual(snapshot["rows"][1]["values"]["Duplicate job"], "Duplicate")
        self.assertEqual(dashboard["summary"]["total"], 5)
        self.assertEqual(dashboard["summary"]["appliedToday"], 1)
        self.assertEqual(dashboard["summary"]["applied"], 1)
        self.assertEqual(dashboard["summary"]["pending"], 2)
        self.assertEqual(dashboard["summary"]["errors"], 1)
        self.assertEqual(dashboard["summary"]["excluded"], 1)
        self.assertEqual(dashboard["dailyVelocity"][-1]["total"], 3)
        self.assertEqual(len(dashboard["statusMix"]), 5)
        self.assertEqual(sum(tier["count"] for tier in dashboard["fitTiers"]), 4)

    def test_application_list_filters_searches_and_pages(self):
        result = self.service.list_applications(
            search="platform",
            status_filter="Pending",
            page=1,
            page_size=1,
            sort_by="Job title",
            sort_dir="asc",
        )

        self.assertEqual(result["total"], 2)
        self.assertEqual(result["pageSize"], 1)
        self.assertEqual(len(result["rows"]), 1)
        self.assertEqual(result["rows"][0]["values"]["Job title"], "Platform Engineer")

    def test_application_list_skips_na_resume_rows_before_pagination(self):
        workbook = load_workbook(self.path)
        worksheet = workbook["Applications"]
        worksheet["C2"] = "  n/a "
        workbook.save(self.path)
        workbook.close()

        result = self.service.list_applications(page=1, page_size=4)

        self.assertEqual(result["total"], 4)
        self.assertEqual(len(result["rows"]), 4)
        self.assertTrue(
            all(
                str(row["values"]["Resume PDF"]).strip().casefold() != "n/a"
                for row in result["rows"]
            )
        )

    def test_application_list_filters_other_statuses(self):
        snapshot = self.service.snapshot()
        target = snapshot["rows"][3]
        self.service.update_status(target["id"], "Closed", snapshot["version"])

        result = self.service.list_applications(status_filter="Other")

        self.assertEqual(result["total"], 1)
        self.assertEqual(result["rows"][0]["values"]["Status"], "Closed")

    def test_application_list_pages_through_all_rows_in_batches(self):
        workbook = load_workbook(self.path)
        worksheet = workbook["Applications"]
        for index in range(120):
            worksheet.append([
                f"https://www.linkedin.com/jobs/view/{1000 + index}/",
                "Applied",
                f"resumes/{1000 + index}.pdf",
                "",
                date.today(),
                75,
                70,
                f"Engineer {index}",
                f"Company {index}",
                "Unique",
            ])
        workbook.save(self.path)
        workbook.close()

        first_page = self.service.list_applications(page=1, page_size=50)
        second_page = self.service.list_applications(page=2, page_size=50)
        last_page = self.service.list_applications(page=3, page_size=50)

        self.assertEqual(first_page["total"], 125)
        self.assertEqual(len(first_page["rows"]), 50)
        self.assertEqual(len(second_page["rows"]), 50)
        self.assertEqual(len(last_page["rows"]), 25)
        self.assertEqual(last_page["totalPages"], 3)

    def test_status_update_is_guarded_and_preserves_rows(self):
        snapshot = self.service.snapshot()
        target = snapshot["rows"][1]
        old_version = snapshot["version"]
        new_version = self.service.update_status(target["id"], "Applied", old_version)

        updated = self.service.snapshot()
        self.assertNotEqual(new_version, old_version)
        self.assertEqual(updated["rows"][1]["values"]["Status"], "Applied")
        self.assertEqual(len(updated["rows"]), 5)

        with self.assertRaises(WorkbookConflict):
            self.service.update_status(target["id"], "Closed", old_version)
        with self.assertRaises(InvalidStatus):
            self.service.update_status(updated["rows"][1]["id"], "Made Up", new_version)

        workbook = load_workbook(self.path, data_only=False)
        worksheet = workbook["Applications"]
        self.assertEqual(worksheet.max_row, 6)
        self.assertEqual(worksheet.max_column, 10)
        self.assertEqual(worksheet["B3"].value, "Applied")
        workbook.close()

    def test_application_lifecycle_statuses_are_available_for_updates(self):
        snapshot = self.service.snapshot()
        expected_statuses = [
            "All",
            "Applied",
            "Interested",
            "To Apply",
            "Apply Manually",
            "Draft-Saved",
            "Draft-Local",
            "Pending",
            "On Hold",
            "Interview",
            "Interviewing",
            "Assessment",
            "Offer",
            "Rejected",
            "Withdrawn",
            "Closed",
            "External",
            "Requires VISA",
            "Needs 2+ Years Of Experience",
            "Excluded",
            "Low-Fit",
            "Low-Match",
            "Stuck",
            "Invalid URL",
            "Error",
            "Other",
        ]
        self.assertEqual(snapshot["statuses"][:len(expected_statuses)], expected_statuses)
        self.assertTrue({"Dry-Run", "Login Error"}.issubset(snapshot["statuses"]))

        updated_version = self.service.update_status(
            snapshot["rows"][0]["id"], "Interviewing", snapshot["version"]
        )
        updated = self.service.snapshot()
        self.assertNotEqual(updated_version, snapshot["version"])
        self.assertEqual(updated["rows"][0]["values"]["Status"], "Interviewing")
        filtered = self.service.list_applications(status_filter="Interviewing")
        self.assertEqual(filtered["total"], 1)
        self.assertEqual(filtered["rows"][0]["values"]["Status"], "Interviewing")


if __name__ == "__main__":
    unittest.main()
