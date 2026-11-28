import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile
from unittest import mock

from openpyxl import Workbook, load_workbook
from openpyxl.styles import PatternFill
from openpyxl.worksheet.table import Table

from jobbot import tracker


class TestTrackerWorkbook(unittest.TestCase):
    def test_tracker_matches_displayed_url_when_old_hyperlinks_are_stale(self):
        headers = ["Date", "ATS score", "Fit", "Job title", "Company", "LinkedIn job", "Status",
                   "Resume PDF", "Note"]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "applications.xlsx"
            resume = Path(temp) / "resume.pdf"
            cover = Path(temp) / "cover_letter.pdf"
            publicis_url = "https://www.linkedin.com/jobs/view/101/"
            ditansource_url = "https://www.linkedin.com/jobs/view/202/"
            wb = Workbook()
            ws = wb.active
            ws.title = "Applications"
            ws.append(headers)
            ws.append([datetime(2026, 11, 3), 90, 80, "Publicis role", "Publicis",
                       publicis_url, "Excluded", "N/A", "N/A"])
            ws.append([datetime(2026, 11, 2), "-", "-", "Ditansource role", "Ditansource",
                       ditansource_url, "Low-Fit", "N/A", "requires experience"])
            ws["F2"].hyperlink = ditansource_url
            ws["F3"].hyperlink = publicis_url
            ws.add_table(Table(displayName="Table1", ref="A1:I3"))
            wb.save(path)

            record = {
                "job_id": ditansource_url,
                "url": ditansource_url,
                "at": "2026-11-04T09:15:26",
                "score": 91,
                "fit": 60,
                "title": "Ditansource role",
                "company": "Ditansource",
                "status": "apply_manually",
                "resume": str(resume),
                "note": f"Cover letter PDF: {cover}; job description: fetched from job page",
            }
            tracker._update_existing_workbook(path, record)

            wb = load_workbook(path)
            ws = wb["Applications"]
            rows = {ws.cell(row, 4).value: row for row in range(2, ws.max_row + 1)}
            publicis_row = rows["Publicis role"]
            ditansource_row = rows["Ditansource role"]
            self.assertEqual(ws.cell(publicis_row, 7).value, "Excluded")
            self.assertEqual(ws.cell(publicis_row, 8).value, "N/A")
            self.assertEqual(ws.cell(ditansource_row, 7).value, "Apply Manually")
            self.assertEqual(ws.cell(ditansource_row, 8).value, str(resume))
            self.assertIn(str(cover), ws.cell(ditansource_row, 9).value)
            for row in (publicis_row, ditansource_row):
                url_cell = ws.cell(row, 6)
                self.assertIn(str(url_cell.value), url_cell.hyperlink.target)
                self.assertEqual(url_cell.hyperlink.ref, url_cell.coordinate)
            self.assertEqual(ws.cell(ditansource_row, 9).hyperlink.target, cover.resolve().as_uri())
            wb.close()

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
            rows_by_title = {ws.cell(row, 4).value: row for row in range(2, ws.max_row + 1)}
            self.assertEqual(ws.cell(rows_by_title["Applied role"], 7).value, "Applied")
            manual_row = rows_by_title["External role"]
            self.assertEqual(ws.cell(manual_row, 7).value, "Apply Manually")
            self.assertEqual(ws.cell(manual_row, 8).value, record["resume"])
            self.assertEqual(ws.tables["Table1"].ref, "A1:I3")
            wb.close()

    def test_existing_link_targets_use_the_default_handler(self):
        url = "https://www.linkedin.com/jobs/view/101/"
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "applications.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.append(["Date", "Status", "LinkedIn job"])
            ws.append([datetime(2026, 11, 3), "Apply Manually", url])
            ws["C2"].hyperlink = f"microsoft-edge:{url}"
            wb.save(path)

            record = {
                "job_id": "101",
                "url": url,
                "at": "2026-11-04T09:15:26",
                "score": 91,
                "fit": 60,
                "title": "Backend role",
                "company": "Acme",
                "status": "apply_manually",
                "resume": "",
                "note": "",
            }
            tracker._update_existing_workbook(path, record)

            wb = load_workbook(path)
            self.assertEqual(wb.active["C2"].hyperlink.target, url)
            wb.close()

    def test_new_tracker_export_embeds_macros_without_python_styles(self):
        row = (
            "linkedin", "101", "Backend role", "Acme",
            "https://www.linkedin.com/jobs/view/101/", "applied", 91, 80,
            "", "note", "2026-11-04T09:15:26",
        )
        fake_db = mock.Mock()
        fake_db.execute.return_value.fetchall.return_value = [row]

        with tempfile.TemporaryDirectory() as temp, \
             mock.patch.object(tracker, "DATA", Path(temp)), \
             mock.patch.object(tracker, "_db", fake_db):
            path = tracker.export_excel()

            self.assertEqual(path.suffix, ".xlsm")
            with ZipFile(path) as workbook_archive:
                self.assertIn("xl/vbaProject.bin", workbook_archive.namelist())
            wb = load_workbook(path, keep_vba=True)
            ws = wb["Applications"]
            self.assertEqual(ws["A1"].value, "Date")
            self.assertEqual(ws["E2"].value, "Backend role")
            self.assertEqual(ws["G2"].hyperlink.target, row[4])
            self.assertEqual(ws["A1"].style_id, 0)
            self.assertEqual(ws["G2"].style_id, 0)
            self.assertEqual(len(ws.conditional_formatting), 0)
            self.assertEqual(len(ws.tables), 0)
            wb.close()

    def test_legacy_xlsx_data_migrates_to_macro_workbook_without_edge_links(self):
        url = "https://www.linkedin.com/jobs/view/101/"
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp)
            legacy_path = data / "applications.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "Applications"
            ws.append(["Date", "Status", "LinkedIn job"])
            ws.append([datetime(2026, 11, 3), "Applied", url])
            ws["C2"].hyperlink = f"microsoft-edge:{url}"
            wb.save(legacy_path)

            with mock.patch.object(tracker, "DATA", data):
                path = tracker.export_excel()

            self.assertTrue(legacy_path.exists())
            self.assertEqual(path.suffix, ".xlsm")
            with ZipFile(path) as workbook_archive:
                self.assertIn("xl/vbaProject.bin", workbook_archive.namelist())
            wb = load_workbook(path, keep_vba=True)
            ws = wb["Applications"]
            self.assertEqual(ws["C2"].hyperlink.target, url)
            self.assertEqual(ws["C2"].style_id, 0)
            wb.close()


if __name__ == "__main__":
    unittest.main()