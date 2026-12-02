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
    def setUp(self):
        self.db = mock.Mock()
        self.db.execute.return_value.fetchall.return_value = []
        self.db.execute.return_value.fetchone.return_value = None
        self.db_patch = mock.patch.object(tracker, "_db", self.db)
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)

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
            self.assertEqual(ws.tables["Table1"].ref, "A1:J3")
            wb.close()

    def test_batch_tracker_updates_write_multiple_records_together(self):
        headers = ["LinkedIn job", "Status", "Resume PDF", "Note", "Date",
                   "ATS score", "Fit", "Job title", "Company"]
        records = [
            {
                "job_id": "101", "url": "https://www.linkedin.com/jobs/view/101/",
                "at": "2026-11-02T09:00:00", "score": 80, "fit": 70,
                "title": "Older role", "company": "Old Co", "status": "excluded",
                "resume": "", "note": "old",
            },
            {
                "job_id": "202", "url": "https://www.linkedin.com/jobs/view/202/",
                "at": "2026-11-03T09:00:00", "score": 90, "fit": 85,
                "title": "Newest role", "company": "New Co", "status": "applied",
                "resume": "", "note": "new",
            },
        ]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "applications.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "Applications"
            ws.append(headers)
            wb.save(path)
            wb.close()

            tracker._update_existing_workbook_batch(path, records)

            wb = load_workbook(path)
            ws = wb["Applications"]
            self.assertEqual([ws["H2"].value, ws["H3"].value], ["Newest role", "Older role"])
            self.assertEqual(ws["A2"].hyperlink.target, f"microsoft-edge:{records[1]['url']}")
            self.assertEqual(ws["A3"].hyperlink.target, f"microsoft-edge:{records[0]['url']}")
            self.assertEqual(ws.max_row, 3)
            wb.close()

    def test_batch_context_defers_and_coalesces_excel_writes(self):
        with tempfile.TemporaryDirectory() as temp, \
             mock.patch.object(tracker, "DATA", Path(temp)):
            path = Path(temp) / "applications.xlsm"
            path.touch()
            with mock.patch.object(tracker, "_update_existing_workbook_batch",
                                   return_value=path) as update:
                with tracker.batch_excel_updates():
                    tracker.record("linkedin", "101", title="Role 1", url="https://example.com/1")
                    tracker.record("linkedin", "202", title="Role 2", url="https://example.com/2")
                    update.assert_not_called()
                update.assert_called_once()
                self.assertEqual(len(update.call_args.args[1]), 2)

    def test_tracker_notes_do_not_include_generated_job_ids(self):
        fake_db = mock.Mock()
        with mock.patch.object(tracker, "_db", fake_db), \
             mock.patch.object(tracker, "export_excel"):
            tracker.record(
                "google", "provider-123", "Java Developer", "Acme", "https://jobs.example/123",
                "apply_manually", note="Apply on employer site.", company_job_id="ACME-417",
            )

        note = fake_db.execute.call_args.args[1][tracker.COLS.index("note")]
        self.assertEqual(note, "Apply on employer site.")

    def test_duplicate_column_checks_urls_and_title_company_pairs(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "applications.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.append(["LinkedIn job", "Job title", "Company", "Note"])
            ws.append(["https://www.linkedin.com/jobs/view/101/", "Java Developer", "Acme", ""])
            ws.append(["https://www.linkedin.com/jobs/view/101/", "Backend Developer", "Elsewhere", ""])
            ws.append(["https://www.linkedin.com/jobs/view/202/", "Java Developer", "Acme", ""])
            ws.append(["https://www.linkedin.com/jobs/view/303/", "Designer", "New Co", ""])
            tracker._ensure_duplicate_column(ws)
            wb.save(path)

            wb = load_workbook(path)
            ws = wb.active
            self.assertEqual(ws["E1"].value, "Duplicate job")
            self.assertIn("COUNTIF($A:$A,A2)>1", ws["E2"].value)
            self.assertIn('A2<>"N/A"', ws["E2"].value)
            self.assertIn("COUNTIFS($B:$B,B3,$C:$C,C3)>1", ws["E3"].value)
            self.assertEqual(ws["E4"].value, ws["E3"].value.replace("B3", "B4").replace("C3", "C4").replace("A3", "A4"))
            self.assertIn('"Duplicate",""', ws["E5"].value)
            wb.close()

    def test_refresh_cleans_generated_note_ids_and_adds_duplicate_column(self):
        first_url = "https://www.linkedin.com/jobs/view/101/"
        second_url = "https://www.linkedin.com/jobs/view/202/"
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "applications.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.title = "Applications"
            ws.append(["Job title", "Company", "LinkedIn job", "Note"])
            ws.append(["Java Developer", "Acme", first_url,
                       "Duplicate ID: 101 | Job ID: 101 | Apply on company site"])
            ws.append(["Java Developer", "Acme", second_url,
                       "Duplicate ID: 202 | Job ID: 202 | Keep this note"])
            wb.save(path)

            tracker._refresh_existing_workbook(path)

            wb = load_workbook(path)
            ws = wb["Applications"]
            self.assertEqual(ws["D2"].value, "Apply on company site")
            self.assertEqual(ws["D3"].value, "Keep this note")
            self.assertEqual(ws["E1"].value, "Duplicate job")
            self.assertIn("COUNTIFS($A:$A,A2,$B:$B,B2)>1", ws["E2"].value)
            self.assertTrue(ws["C2"].hyperlink.target.startswith("microsoft-edge:"))
            wb.close()

    def test_refresh_builds_dashboard_without_changing_application_rows(self):
        headers = ["LinkedIn job", "Status", "Resume PDF", "Note", "Date", "ATS score",
                   "Fit", "Job title", "Company"]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "applications.xlsm"
            wb = Workbook()
            ws = wb.active
            ws.title = "Applications"
            ws.append(headers)
            ws.append(["https://example.com/1", "Applied", "N/A", "Useful note",
                       datetime(2026, 11, 3), 90, 80, "Engineer", "Example Co"])
            ws.append(["https://example.com/2", "Error", "N/A", "Another note",
                       datetime(2026, 11, 2), 70, 60, "Analyst", "Sample Inc"])
            wb.create_sheet("Visualise Data")
            wb.save(path)
            wb.close()

            tracker._refresh_existing_workbook(path)

            wb = load_workbook(path)
            applications = wb["Applications"]
            dashboard = wb["Visualise Data"]
            self.assertEqual(applications.max_row, 3)
            self.assertEqual(applications["H2"].value, "Engineer")
            self.assertEqual(applications["I3"].value, "Sample Inc")
            self.assertIn("TODAY()", dashboard["A4"].value)
            self.assertIn("WEEKDAY(TODAY(),2)", dashboard["D4"].value)
            self.assertIn("DATE(YEAR(TODAY())", dashboard["G4"].value)
            self.assertIn("COUNTA(", dashboard["J4"].value)
            self.assertIn("COUNTIF(", dashboard["A8"].value)
            self.assertIn("COUNTIF(", dashboard["E8"].value)
            self.assertIn("COUNTIF(", dashboard["I8"].value)
            self.assertIn("COUNTIFS(", dashboard["R2"].value)
            self.assertIn("COUNTIF(", dashboard["R11"].value)
            self.assertIn("ROW(A1)+1", dashboard["B27"].value)
            self.assertIn("'Applications'!$H:$H", dashboard["B27"].value)
            self.assertIn("'Applications'!$J:$J", dashboard["L27"].value)
            self.assertEqual(dashboard["L1"].value, "Light mode")
            self.assertEqual(
                dashboard.data_validations.dataValidation[0].formula1,
                '"Light mode,Dark mode"',
            )
            self.assertEqual(len(dashboard._charts), 2)
            self.assertEqual(dashboard._charts[0].type, "col")
            self.assertEqual(dashboard._charts[1].__class__.__name__, "DoughnutChart")
            self.assertTrue(dashboard.column_dimensions["Q"].hidden)
            self.assertEqual(wb.active, dashboard)
            self.assertTrue(wb.calculation.fullCalcOnLoad)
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
            self.assertEqual(ws.tables["Table1"].ref, "A1:J3")
            wb.close()

    def test_existing_link_targets_open_with_edge(self):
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
            self.assertEqual(wb.active["C2"].hyperlink.target, f"microsoft-edge:{url}")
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
            self.assertEqual([ws.cell(1, col).value for col in range(1, 10)], [
                "LinkedIn job", "Status", "Resume PDF", "Note", "Date",
                "ATS score", "Fit", "Job title", "Company",
            ])
            self.assertEqual(ws["H2"].value, "Backend role")
            self.assertEqual(ws["A2"].hyperlink.target, f"microsoft-edge:{row[4]}")
            self.assertEqual(ws["E2"].value, datetime(2026, 11, 4, 9, 15, 26))
            self.assertEqual(ws["E2"].number_format, "ddd, mmm dd, yyyy")
            self.assertEqual(ws["J1"].value, "Duplicate job")
            self.assertIn("COUNTIF($A:$A,A2)>1", ws["J2"].value)
            self.assertEqual(ws["A1"].style_id, 0)
            self.assertEqual(ws["A2"].style_id, 0)
            self.assertEqual(ws.freeze_panes, "B2")
            self.assertIn("COUNTIF($A:$A,A2)>1", ws["J2"].value)
            self.assertEqual(len(ws.tables), 0)
            wb.close()

    def test_legacy_xlsx_data_migrates_to_macro_workbook_with_edge_links(self):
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
            self.assertEqual(ws["C2"].hyperlink.target, f"microsoft-edge:{url}")
            self.assertEqual(ws["D1"].value, "Duplicate job")
            self.assertEqual(ws["C2"].style_id, 0)
            wb.close()


if __name__ == "__main__":
    unittest.main()