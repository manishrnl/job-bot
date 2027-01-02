import tempfile
import csv
import json
import runpy
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.parse import parse_qs, urlparse

from jobbot import jobpage
from jobbot.platforms import linkedin, linkedin_public


class TestLinkedInManualPreparation(unittest.TestCase):
    def test_jobs_csv_removes_successes_and_marks_errors(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_csv_update")
        update_csv = cli["_update_jobs_csv"]

        with tempfile.TemporaryDirectory() as temp:
            csv_path = Path(temp) / "Jobs.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=["Link", "Role", "Status"])
                writer.writeheader()
                writer.writerow({"Link": "https://jobs.example.com/success", "Role": "Engineer", "Status": "Open"})
                writer.writerow({"Link": "https://jobs.example.com/error", "Role": "Analyst", "Status": "Open"})

            update_csv(
                csv_path,
                delete_urls={"https://jobs.example.com/success"},
                status_urls={"https://jobs.example.com/error": "Error"},
            )

            with csv_path.open("r", encoding="utf-8-sig", newline="") as csv_file:
                rows = list(csv.DictReader(csv_file))

            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["Link"], "https://jobs.example.com/error")
            self.assertEqual(rows[0]["Status"], "Error")

    def test_prepare_command_fetches_job_fields_from_url_without_jd_file(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_cli")
        url = "https://jobs.example.com/careers/123"
        extracted = {
            "url": url, "title": "Java Engineer", "company": "Example Co",
            "jd": "Java and Spring Boot role description from the page " * 4,
        }
        resume = {"headline": "Java Engineer"}
        report = {
            "score": 91, "keyword_score": 55, "matched": [], "missing_must": [],
            "missing_nice": [], "quantified_pct": 100, "bullets": 0, "ai_tells": [], "gaps": [],
        }

        with tempfile.TemporaryDirectory() as temp:
            resume_pdf = Path(temp) / "resume.pdf"
            cover_pdf = Path(temp) / "cover_letter.pdf"
            with mock.patch.object(jobpage, "extract", return_value=extracted) as extract, \
                 mock.patch.object(cli["prof"], "load", return_value={"name": "Candidate"}), \
                 mock.patch.object(cli["tailor"], "tailor", return_value=(resume, report)) as tailor_resume, \
                 mock.patch.object(cli["coverletter"], "write", return_value="Cover letter body"), \
                 mock.patch.object(cli["render"], "slug", return_value="example_java_engineer"), \
                 mock.patch.object(cli["render"], "save", return_value=resume_pdf), \
                 mock.patch.object(cli["render"], "save_cover_letter", return_value=cover_pdf), \
                 mock.patch.object(cli["tracker"], "record") as record, \
                 mock.patch.dict(cli["cmd_prepare"].__globals__, {"report_table": lambda *_: None}):
                cli["cmd_prepare"](SimpleNamespace(jd=None, url=url, title="", company=""))

            extract.assert_called_once_with(url)
            tailor_resume.assert_called_once_with({"name": "Candidate"}, extracted["jd"],
                                                  "Java Engineer", "Example Co")
            args = record.call_args.args
            self.assertEqual(args[2:6], ("Java Engineer", "Example Co", url, "apply_manually"))
            self.assertEqual(Path(args[7]), resume_pdf)
            self.assertIn(str(cover_pdf), args[8])
            metadata = json.loads(resume_pdf.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertEqual(metadata["job"]["jd_source"], "job page")

    def test_prepare_command_accepts_jd_only_without_url(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_cli")
        resume = {"headline": "Java Engineer"}
        report = {"score": 90}

        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            resume_pdf = temp_path / "resume.pdf"
            cover_pdf = temp_path / "cover_letter.pdf"
            with mock.patch.object(cli["prof"], "load", return_value={"name": "Candidate"}), \
                 mock.patch.object(cli["tailor"], "tailor", return_value=(resume, report)) as tailor_resume, \
                 mock.patch.object(cli["coverletter"], "write", return_value="Cover letter body"), \
                 mock.patch.object(cli["render"], "slug", return_value="acme_java_engineer"), \
                 mock.patch.object(cli["render"], "save", return_value=resume_pdf), \
                 mock.patch.object(cli["render"], "save_cover_letter", return_value=cover_pdf), \
                 mock.patch.object(cli["tracker"], "record") as record, \
                 mock.patch.dict(cli["cmd_prepare"].__globals__, {"report_table": lambda *_: None}):
                cli["cmd_prepare"](SimpleNamespace(
                    jd=None,
                    jd_text="Java and Spring Boot role",
                    url="",
                    title="Java Engineer",
                    company="Example Co",
                ))

            tailor_resume.assert_called_once_with(
                {"name": "Candidate"}, "Java and Spring Boot role", "Java Engineer", "Example Co")
            args = record.call_args.args
            self.assertTrue(args[1].startswith("jd:"))
            self.assertEqual(args[2:6], ("Java Engineer", "Example Co", "", "apply_manually"))

    def test_prepare_command_saves_and_tracks_manual_documents(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_cli")
        resume = {"headline": "Java Engineer"}
        report = {
            "score": 91, "keyword_score": 55, "matched": [], "missing_must": [],
            "missing_nice": [], "quantified_pct": 100, "bullets": 0, "ai_tells": [], "gaps": [],
        }

        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            jd_path = temp_path / "role.txt"
            jd_path.write_text("Java and Spring Boot role", encoding="utf-8")
            resume_pdf = temp_path / "resume.pdf"
            cover_pdf = temp_path / "cover_letter.pdf"
            with mock.patch.object(cli["prof"], "load", return_value={"name": "Candidate"}), \
                 mock.patch.object(cli["tailor"], "tailor", return_value=(resume, report)), \
                 mock.patch.object(cli["coverletter"], "write", return_value="Cover letter body"), \
                 mock.patch.object(cli["render"], "slug", return_value="acme_java_engineer"), \
                 mock.patch.object(cli["render"], "save", return_value=resume_pdf), \
                 mock.patch.object(cli["render"], "save_cover_letter", return_value=cover_pdf), \
                 mock.patch.object(cli["tracker"], "record") as record, \
                 mock.patch.dict(cli["cmd_prepare"].__globals__, {"report_table": lambda *_: None}):
                cli["cmd_prepare"](SimpleNamespace(
                    jd=str(jd_path), url="https://jobs.example.com/123", title="", company="",
                ))

            args = record.call_args.args
            self.assertEqual(args[:7], (
                "manual", "https://jobs.example.com/123", "Java Engineer", "jobs.example.com",
                "https://jobs.example.com/123", "apply_manually", 91,
            ))
            self.assertEqual(Path(args[7]), resume_pdf)
            self.assertIn(str(cover_pdf), args[8])
            metadata = json.loads(resume_pdf.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertEqual(metadata["cover_letter_pdf"], str(cover_pdf))

    def test_limit_response_is_manual_and_keeps_resume_and_cover_letter_paths(self):
        class Locator:
            def __init__(self):
                self.first = self

            def wait_for(self, **kwargs):
                pass

            def click(self, **kwargs):
                pass

        class Page:
            url = "https://www.linkedin.com/jobs/view/123/"

            def goto(self, *args, **kwargs):
                pass

            def locator(self, selector):
                return Locator()

        job = {
            "id": "123", "title": "Backend Engineer", "company": "Acme",
            "url": Page.url, "jd": "Java", "resume": {"name": "Candidate"},
            "report": {"score": 90}, "cover_letter": "Letter text",
        }
        with tempfile.TemporaryDirectory() as temp:
            resume_pdf = Path(temp) / "resume.pdf"
            cover_pdf = Path(temp) / "cover_letter.pdf"
            with mock.patch.object(linkedin.render, "save", return_value=resume_pdf), \
                 mock.patch.object(linkedin.render, "save_cover_letter", return_value=cover_pdf), \
                 mock.patch.object(linkedin.answers, "set_context"), \
                 mock.patch.object(linkedin, "find_apply_scope", return_value=object()), \
                 mock.patch.object(linkedin, "run_easy_apply", return_value="apply_manually"):
                status, note = linkedin.apply_job(None, Page(), {}, job, False)

            metadata = json.loads(resume_pdf.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertEqual(status, "apply_manually")
            self.assertIn(str(resume_pdf), note)
            self.assertIn(str(cover_pdf), note)
            self.assertEqual(metadata["cover_letter_pdf"], str(cover_pdf))

    def test_easy_apply_limit_message_is_detected_before_form_actions(self):
        class Scope:
            def inner_text(self):
                return "You've reached the maximum number of applications you can submit today."

        messages = []
        status = linkedin.run_easy_apply(None, Scope(), "resume.pdf", "cover.pdf", False, messages.append)
        self.assertEqual(status, "apply_manually")
        self.assertTrue(any("limit reached" in message for message in messages))

    def test_limit_response_after_submit_click_uses_manual_fallback(self):
        class Locator:
            def __init__(self, click_action=None, count=0):
                self.first = self
                self.click_action = click_action
                self.item_count = count

            def count(self):
                return self.item_count

            def is_visible(self):
                return True

            def is_checked(self):
                return False

            def click(self, **kwargs):
                if self.click_action:
                    self.click_action()

        class Scope:
            def __init__(self):
                self.submitted = False
                self.submit = Locator(lambda: setattr(self, "submitted", True), count=1)

            def inner_text(self):
                if self.submitted:
                    return "You've reached the maximum number of applications you can submit today."
                return ""

            def get_by_role(self, role, name=None):
                return self.submit

            def locator(self, selector):
                return Locator(count=0)

        class Page:
            def locator(self, selector):
                return Locator(count=1)

        scope = Scope()
        page = Page()
        with mock.patch.object(linkedin, "pause"), \
             mock.patch.object(linkedin.formfill, "has_file_field", return_value=False), \
             mock.patch.object(linkedin.formfill, "upload_via_button", return_value=True), \
             mock.patch.object(linkedin.formfill, "fill"), \
             mock.patch.object(linkedin.formfill, "has_uploaded_file", return_value=True), \
             mock.patch.dict(linkedin.CFG["apply"], {"follow_companies": False}):
            status = linkedin.run_easy_apply(page, scope, "resume.pdf", "cover.pdf", False, lambda _: None)

        self.assertTrue(scope.submitted)
        self.assertEqual(status, "apply_manually")

    def test_apply_limit_continues_after_browser_errors(self):
        jobs = [
            {
                "id": str(job_id), "title": f"Role {job_id}", "company": "Acme",
                "url": f"https://www.linkedin.com/jobs/view/{job_id}/", "jd": "Java backend",
            }
            for job_id in range(1, 4)
        ]

        def prepare(_profile, job):
            return {**job, "resume": {}, "report": {"score": 90}, "fit": 80}

        with mock.patch.object(linkedin, "ensure_login"), \
             mock.patch.object(linkedin, "discover", return_value=iter(jobs)), \
             mock.patch.object(linkedin, "prepare", side_effect=prepare), \
             mock.patch.object(linkedin, "apply_job", side_effect=[
                 ("error", "form not found"), ("apply_manually", "offsite"), ("applied", ""),
             ]) as apply_job, \
             mock.patch.object(linkedin, "report_table"), \
             mock.patch.object(linkedin.tracker, "record") as record, \
             mock.patch.dict(linkedin.CFG["apply"], {
                 "parallel_resumes": 1,
                 "delay_seconds": [0, 0],
                 "min_match_score": 0,
             }):
            submitted = linkedin.apply(None, None, {}, ["Java"], "India", 2)

        statuses = [call.args[5] for call in record.call_args_list]
        self.assertEqual(apply_job.call_count, 3)
        self.assertEqual(statuses, ["error", "apply_manually", "applied"])
        self.assertEqual(submitted, 1)

    def test_regular_discovery_includes_offsite_jobs(self):
        candidate = {
            "id": "321", "title": "Backend Engineer", "company": "Acme",
            "url": "https://www.linkedin.com/jobs/view/321/", "location": "Bengaluru, India",
        }
        offsite_job = {
            **candidate,
            "jd": "Entry-level Java and Spring Boot " * 10,
            "easy_apply": False,
        }
        with mock.patch.object(linkedin.linkedin_public, "search", return_value=iter([candidate])) as search, \
             mock.patch.object(linkedin.linkedin_public, "details_many", return_value=iter([offsite_job])), \
               mock.patch.object(linkedin.ats, "quick_match", return_value=["Java", "Spring Boot"]), \
               mock.patch.object(linkedin.tracker, "record"), \
               mock.patch.dict(linkedin.CFG["visa"], {"countries": ["India"]}):
            found = list(linkedin.discover({}, ["Backend Engineer"], "India", 1))

        self.assertEqual(found, [offsite_job])
        self.assertFalse(search.call_args.kwargs["easy_apply_only"])

    def test_manual_search_does_not_apply_easy_apply_filter(self):
        with mock.patch.object(linkedin_public, "_get", return_value="") as get:
            list(linkedin_public.search("Java Developer", "India", 1, easy_apply_only=False))
        query = parse_qs(urlparse(get.call_args.args[0]).query)
        self.assertNotIn("f_AL", query)

    def test_global_search_omits_location_and_linkedin_experience_ids(self):
        with mock.patch.object(linkedin_public, "_get", return_value="") as get:
            list(linkedin_public.search("Java Developer", "", 1, easy_apply_only=False))
        query = parse_qs(urlparse(get.call_args.args[0]).query)
        self.assertNotIn("location", query)
        self.assertNotIn("f_E", query)

    def test_manual_resume_is_saved_and_marked_for_manual_application(self):
        job = {
            "id": "123", "title": "Backend Engineer", "company": "Acme",
            "url": "https://www.linkedin.com/jobs/view/123/", "jd": "Java and Spring Boot",
        }
        resume = {"name": "Candidate"}
        report = {
            "score": 90, "matched": [], "missing_must": [], "missing_nice": [],
            "quantified_pct": 100, "bullets": 1, "ai_tells": [], "gaps": [],
        }
        with tempfile.TemporaryDirectory() as temp:
            pdf = Path(temp) / "candidate_resume.pdf"
            with mock.patch.object(linkedin, "discover", return_value=iter([job])), \
                 mock.patch.object(linkedin, "prepare", return_value={
                     **job, "resume": resume, "report": report, "fit": 80,
                 }) as prepare, \
                 mock.patch.object(linkedin.render, "save", return_value=pdf), \
                 mock.patch.object(linkedin, "report_table"), \
                 mock.patch.object(linkedin.tracker, "record") as record:
                count = linkedin.prepare_manual({}, ["Backend Engineer"], "India", 1)

            self.assertEqual(count, 1)
            self.assertFalse(prepare.call_args.kwargs["include_cover_letter"])
            self.assertEqual(record.call_args.args[5], "apply_manually")
            self.assertEqual(record.call_args.args[6], 90)
            self.assertTrue(pdf.with_suffix(".json").exists())

    def test_missing_easy_apply_button_returns_manual_status_without_submit(self):
        class Locator:
            def __init__(self):
                self.first = self

            def wait_for(self, **kwargs):
                raise TimeoutError("button not found")

            def count(self):
                return 1

            def inner_text(self):
                return ""

        class Page:
            url = "https://www.linkedin.com/jobs/view/123/"

            def goto(self, *args, **kwargs):
                pass

            def locator(self, selector):
                return Locator()

        job = {
            "id": "123", "title": "Backend Engineer", "company": "Acme",
            "url": Page.url, "jd": "Java and Spring Boot", "resume": {},
            "report": {}, "cover_letter": "letter",
        }
        with tempfile.TemporaryDirectory() as temp:
            resume_pdf = Path(temp) / "resume.pdf"
            with mock.patch.object(linkedin.render, "save", return_value=resume_pdf), \
                 mock.patch.object(linkedin.render, "save_cover_letter", return_value=Path(temp) / "cover.pdf"), \
                 mock.patch.object(linkedin.answers, "set_context"), \
                 mock.patch.object(linkedin, "dump"), \
                 mock.patch.object(linkedin, "run_easy_apply") as submit:
                result = linkedin.apply_job(None, Page(), {}, job, False)

            self.assertEqual(result[0], "apply_manually")
            self.assertIn("company website", result[1])
            submit.assert_not_called()
            self.assertTrue(resume_pdf.with_suffix(".json").exists())

    def test_nonexistent_linkedin_page_message_is_saved_in_manual_note(self):
        message = "This page doesn\u2019t exist Please check your URL or return to LinkedIn home."

        class Locator:
            def __init__(self):
                self.first = self

            def wait_for(self, **kwargs):
                raise TimeoutError("no Easy Apply button")

            def count(self):
                return 1

            def inner_text(self):
                return message

        class Page:
            url = "https://www.linkedin.com/jobs/view/123/"

            def goto(self, *args, **kwargs):
                pass

            def locator(self, selector):
                return Locator()

        job = {
            "id": "123", "title": "Backend Engineer", "company": "Acme",
            "url": Page.url, "jd": "Java", "resume": {}, "report": {}, "cover_letter": "Letter",
        }
        with tempfile.TemporaryDirectory() as temp:
            resume_pdf = Path(temp) / "resume.pdf"
            cover_pdf = Path(temp) / "cover_letter.pdf"
            with mock.patch.object(linkedin.render, "save", return_value=resume_pdf), \
                 mock.patch.object(linkedin.render, "save_cover_letter", return_value=cover_pdf), \
                 mock.patch.object(linkedin.answers, "set_context"), \
                 mock.patch.object(linkedin, "dump"):
                status, note = linkedin.apply_job(None, Page(), {}, job, False)

        self.assertEqual(status, "apply_manually")
        self.assertIn(message, note)
        self.assertIn(str(resume_pdf), note)
        self.assertIn(str(cover_pdf), note)


if __name__ == "__main__":
    unittest.main()