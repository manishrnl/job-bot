import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from openpyxl import Workbook, load_workbook
from openpyxl.styles import PatternFill
from openpyxl.worksheet.table import Table

from jobbot import tracker


class TestTrackerWorkbook(unittest.TestCase):
    def test_existing_rows_sort_newest_first_without_losing_row_data(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "applications.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.append(["Date", "Job title", "Status", "LinkedIn job"])
            ws.append([datetime(2026, 11, 1), "Old job", "Applied",
                       "https://www.linkedin.com/jobs/view/101/"])
            ws.append([datetime(2026, 11, 3), "Newest job", "Closed",
                       "https://www.linkedin.com/jobs/view/303/"])
            ws.append([datetime(2026, 11, 2), "Middle job", "Apply Manually",
                       "https://www.linkedin.com/jobs/view/202/"])
            ws["B2"].fill = PatternFill("solid", fgColor="FF0000")
            ws["D2"].hyperlink = ws["D2"].value
            wb.save(path)

            wb = load_workbook(path)
            ws = wb.active
            tracker._sort_rows_newest_first(ws, 1)
            wb.save(path)

            wb = load_workbook(path)
            ws = wb.active
            self.assertEqual([ws.cell(row, 2).value for row in range(2, 5)],
                             ["Newest job", "Middle job", "Old job"])
            self.assertEqual(ws["D4"].hyperlink.target,
                             "https://www.linkedin.com/jobs/view/101/")
            self.assertTrue(ws["B4"].fill.fgColor.rgb.endswith("FF0000"))
            wb.close()

    def test_new_records_are_inserted_at_top(self):
        headers = ["Date", "ATS score", "Fit", "Job title", "Company", "LinkedIn job", "Status",
                   "Resume PDF", "Note"]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "applications.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "Applications"
            ws.append(headers)
            ws.append([datetime(2026, 11, 2), 80, 70, "Older job", "Old Co",
                       "https://www.linkedin.com/jobs/view/101/", "Applied", "N/A", "kept"])
            ws.add_table(Table(displayName="Table1", ref="A1:I2"))
            wb.save(path)

            record = {
                "job_id": "202",
                "url": "https://www.linkedin.com/jobs/view/202/",
                "at": "2026-11-03T19:00:00",
                "score": 90,
                "fit": 85,
                "title": "Newest job",
                "company": "New Co",
                "status": "apply_manually",
                "resume": str(Path(temp) / "resume.pdf"),
                "note": "Manual",
            }
            tracker._update_existing_workbook(path, record)

            wb = load_workbook(path)
            ws = wb["Applications"]
            self.assertEqual(ws.cell(2, 4).value, "Newest job")
            self.assertEqual(ws.cell(2, 7).value, "Apply Manually")
            self.assertEqual(ws.cell(3, 4).value, "Older job")
            self.assertEqual(ws.cell(3, 7).value, "Applied")
            self.assertEqual(ws.tables["Table1"].ref, "A1:I3")
            wb.close()

    def test_workbook_only_applied_and_closed_statuses_are_final(self):
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp)
            wb = Workbook()
            ws = wb.active
            ws.title = "Applications"
            ws.append(["LinkedIn job", "Status"])
            ws.append(["https://www.linkedin.com/jobs/view/101/", "Applied"])
            ws.append(["https://www.linkedin.com/jobs/view/202/", "Closed"])
            wb.save(data / "applications.xlsx")

            with mock.patch.object(tracker, "DATA", data):
                self.assertTrue(tracker.seen("linkedin", "101"))
                self.assertTrue(tracker.seen("linkedin", "202"))
                self.assertFalse(tracker.seen("linkedin", "303"))

    def test_preserves_reordered_columns_and_manual_statuses(self):
        headers = ["Date", "ATS score", "Fit", "Job title", "Company", "LinkedIn job", "Status",
                   "Resume PDF", "Note"]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "applications.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "Applications"
            ws.append(headers)
            ws.append([datetime(2026, 11, 3), 80, 60, "Applied role", "Acme",
                       "https://www.linkedin.com/jobs/view/101/", "Applied", "N/A", "N/A"])
            ws.append([datetime(2026, 11, 3), "-", "-", "External role", "Example Co",
                       "https://www.linkedin.com/jobs/view/202/", "External", "N/A", "N/A"])
            ws.add_table(Table(displayName="Table1", ref="A1:I3"))
            wb.save(path)

            record = {
                "job_id": "202",
                "url": "https://www.linkedin.com/jobs/view/202/",
                "at": "2026-11-03T19:00:00",
                "score": 88,
                "fit": 76,
                "title": "External role",
                "company": "Example Co",
                "status": "apply_manually",
                "resume": str(Path(temp) / "resume.pdf"),
                "note": "Offsite application",
            }
            tracker._update_existing_workbook(path, record)

            wb = load_workbook(path)
            ws = wb["Applications"]
            self.assertEqual([ws.cell(1, col).value for col in range(1, 10)], headers)
            self.assertEqual(ws.cell(2, 7).value, "Applied")
            self.assertEqual(ws.cell(3, 7).value, "Apply Manually")
            self.assertEqual(ws.cell(3, 8).value, record["resume"])
            self.assertEqual(ws.tables["Table1"].ref, "A1:I3")
            wb.close()


if __name__ == "__main__":
    unittest.main()