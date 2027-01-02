import json
import runpy
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError
from unittest import mock
from urllib.parse import parse_qs, urlparse

from jobbot.platforms import google_jobs, public_search


GOOGLE_JOBS_HTML = """
<html><body>
  <div class="EimVGf" data-job-id="google-1">
    <div class="BjJfJf PUpOsf">Python Engineer</div>
    <div class="vNEEBe">Acme Systems</div>
    <div class="Qk80Jf">Remote</div>
    <a href="/url?q=https%3A%2F%2Fcareers.example.com%2Fjobs%2Fpython">Apply</a>
  </div>
  <div class="EimVGf" data-job-id="google-2">
    <div class="BjJfJf PUpOsf">Backend Developer</div>
    <div class="vNEEBe">Example Inc</div>
    <div class="Qk80Jf">New York</div>
    <a href="https://jobs.example.org/backend">Apply</a>
  </div>
</body></html>
"""

GOOGLE_JOBS_UPDATED_HTML = """
<html><body>
  <div class="EimVGf" data-share-url="https://www.google.com/search?ibp=htl;jobs#fpstate=tldetail">
    <div class="tNxQIb PUpOsf">Product Engineer</div>
    <div class="wHYlTd MKCbgd a3jPc">New Acme</div>
    <div class="wHYlTd FqK3wc MKCbgd">Remote</div>
    <a href="/url?url=https%3A%2F%2Fcareers.example.com%2Fjobs%2Fproduct">Apply</a>
  </div>
</body></html>
"""


class TestGoogleJobSearch(unittest.TestCase):
    def test_google_dispatch_parses_and_unwraps_job_cards(self):
        with mock.patch.object(public_search, "_get", return_value=GOOGLE_JOBS_HTML) as get:
            jobs = list(public_search.search("google", ["Python Engineer"], "Remote", 5))

        self.assertEqual(len(jobs), 2)
        self.assertEqual(jobs[0], {
            "id": "google-1",
            "title": "Python Engineer",
            "company": "Acme Systems",
            "location": "Remote",
            "url": "https://careers.example.com/jobs/python",
        })
        query = parse_qs(urlparse(get.call_args.args[0]).query)
        self.assertIn("Python Engineer", query["q"][0])
        self.assertIn("Remote", query["q"][0])
        self.assertEqual(query["udm"], ["8"])
        self.assertNotIn("ibp", query)

    def test_google_search_parses_updated_job_card_classes(self):
        with mock.patch.object(public_search, "_get", return_value=GOOGLE_JOBS_UPDATED_HTML):
            jobs = list(public_search.search("google", ["Product Engineer"], "Remote", 5))

        self.assertEqual(jobs, [{
            "id": "https://careers.example.com/jobs/product",
            "title": "Product Engineer",
            "company": "New Acme",
            "location": "Remote",
            "url": "https://careers.example.com/jobs/product",
        }])

    def test_google_search_skips_known_job_and_respects_limit(self):
        with mock.patch.object(public_search, "_get", return_value=GOOGLE_JOBS_HTML):
            jobs = list(public_search.search(
                "google", ["Python Engineer"], "", 1, skip=lambda job_id: job_id == "google-1"
            ))

        self.assertEqual([job["id"] for job in jobs], ["google-2"])

    def test_google_search_applies_one_hour_filter(self):
        with mock.patch.object(public_search, "_get", return_value=GOOGLE_JOBS_HTML) as get:
            list(public_search.google_search(["Java Developer"], "Delhi", 5, posted="1h"))

        query = parse_qs(urlparse(get.call_args.args[0]).query)
        self.assertEqual(query["tbs"], ["qdr:h"])
        self.assertIn("Java Developer", query["q"][0])
        self.assertEqual(get.call_args.kwargs, {"tries": 1})

    def test_google_search_query_uses_configured_exclusions_and_requirements(self):
        settings = {
            "experience_level": "fresher",
            "exclude_title_words": ["senior", "lead", "manager"],
            "exclude_skills": ["Angular", "C#"],
            "required_skills_any": ["Java", "React", "Spring Boot"],
            "max_required_experience_years": 1,
        }
        query = public_search._google_configured_query("Java Developer", "Delhi", settings)

        self.assertIn("fresher", query)
        self.assertIn("Java Developer", query)
        self.assertIn("Delhi", query)

    def test_google_search_reports_each_search_url(self):
        urls = []
        with mock.patch.object(public_search, "_get", return_value=GOOGLE_JOBS_HTML), \
             mock.patch.object(public_search.time, "sleep"):
            list(public_search.google_search(
                ["Java Developer", "Backend Engineer"], "New Delhi, India", 5,
                posted="1h", on_query=urls.append,
            ))

        self.assertEqual(len(urls), 2)
        queries = [parse_qs(urlparse(url).query) for url in urls]
        self.assertIn("Java Developer", queries[0]["q"][0])
        self.assertIn("Backend Engineer", queries[1]["q"][0])
        self.assertTrue(all(query["tbs"] == ["qdr:h"] for query in queries))

    def test_google_search_stops_after_challenge_response(self):
        challenge = "<html><body>Our systems have detected unusual traffic.</body></html>"
        status = []
        with mock.patch.object(public_search, "_get", return_value=challenge) as get, \
             mock.patch.object(public_search, "_GoogleRenderer") as renderer:
            jobs = list(public_search.google_search(
                ["Java Developer", "Backend Engineer"], "", 5, on_status=status.append,
            ))

        self.assertEqual(jobs, [])
        self.assertEqual(get.call_count, 1)
        renderer.assert_not_called()
        self.assertIn("request context differs", status[0])
        self.assertIn("without retrying or bypassing", status[0])

    def test_serpapi_google_jobs_search_maps_results_without_logging_api_key(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "jobs_results": [{
                "job_id": "job-123",
                "title": "Java Engineer",
                "company_name": "Acme",
                "location": "Delhi",
                "description": "Java and Spring Boot role " * 8,
                "apply_options": [{"link": "https://careers.example.com/jobs/123"}],
            }],
        }).encode()
        displayed_urls = []
        with mock.patch.object(public_search.urllib.request, "urlopen", return_value=response) as urlopen:
            jobs = list(public_search.google_jobs_api_search(
                ["Java Engineer"], "Delhi", 5, "test-secret-key", on_query=displayed_urls.append,
            ))

        self.assertEqual(jobs[0]["id"], "job-123")
        self.assertEqual(jobs[0]["url"], "https://careers.example.com/jobs/123")
        self.assertTrue(jobs[0]["jd"].startswith("Java and Spring Boot"))
        self.assertNotIn("test-secret-key", displayed_urls[0])
        self.assertIn("test-secret-key", urlopen.call_args.args[0].full_url)

    def test_serpapi_remote_location_is_query_only(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "jobs_results": [],
        }).encode()
        displayed_urls = []
        with mock.patch.object(public_search.urllib.request, "urlopen", return_value=response) as urlopen:
            list(public_search.google_jobs_api_search(
                ["Java Developer"],
                "Remote",
                5,
                "test-secret-key",
                on_query=displayed_urls.append,
            ))

        request_url = urlopen.call_args.args[0].full_url
        params = parse_qs(urlparse(request_url).query)
        self.assertNotIn("location", params)
        self.assertIn("Remote", params["q"][0])
        preview_params = parse_qs(urlparse(displayed_urls[0]).query)
        self.assertIn("Java Developer", preview_params["q"][0])

    def test_serpapi_http_errors_include_redacted_provider_message(self):
        error = HTTPError(
            "https://serpapi.com/search.json",
            400,
            "Bad Request",
            None,
            BytesIO(b'{"error":"Invalid API key: test-secret-key"}'),
        )
        status = []

        with mock.patch.object(public_search.urllib.request, "urlopen", side_effect=error):
            jobs = list(public_search.google_jobs_api_search(
                ["Java Developer"], "Delhi", 5, "test-secret-key", on_status=status.append,
            ))

        self.assertEqual(jobs, [])
        self.assertIn("HTTP 400: Invalid API key: [redacted]", status[0])
        self.assertNotIn("test-secret-key", status[0])

    def test_google_search_renders_javascript_results(self):
        with mock.patch.object(public_search, "_get", return_value="<html>Enable JavaScript</html>"), \
             mock.patch.object(public_search, "_GoogleRenderer") as renderer_type:
            renderer_type.return_value.get.return_value = GOOGLE_JOBS_HTML
            jobs = list(public_search.google_search(["Python Engineer"], "Remote", 1))

        self.assertEqual([job["id"] for job in jobs], ["google-1"])
        renderer_type.return_value.get.assert_called_once()
        renderer_type.return_value.close.assert_called_once()

    def test_google_search_reports_cards_without_external_links(self):
        cards_without_links = """
        <div class="EimVGf" data-job-id="google-1">
          <div class="BjJfJf">Python Engineer</div>
        </div>
        """
        status = []
        with mock.patch.object(public_search, "_get", return_value=cards_without_links), \
             mock.patch.object(public_search, "_GoogleRenderer") as renderer_type, \
             mock.patch.object(public_search.time, "sleep"):
            renderer_type.return_value.get.return_value = cards_without_links
            jobs = list(public_search.google_search(["Python Engineer"], "", 5, on_status=status.append))

        self.assertEqual(jobs, [])
        renderer_type.return_value.get.assert_called_once()
        self.assertIn("no external application links", status[-1])

    def test_profile_search_keywords_use_role_fields_and_deduplicate(self):
        profile = {
            "headline": "Java Developer",
            "contact": {"location": "Delhi"},
            "experience": [{"title": "Backend Engineer"}, {"title": "Java Developer"}],
        }

        keywords = google_jobs.profile_search_keywords(profile, ["Backend Engineer", "Spring Developer"])

        self.assertEqual(keywords, ["Java Developer", "Backend Engineer", "Spring Developer"])

    def test_google_apply_uses_profile_defaults_and_accepts_positional_query(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_cli")
        profile = {
            "headline": "Java Developer",
            "contact": {"location": "Delhi"},
            "experience": [{"title": "Backend Engineer"}],
        }

        with mock.patch.object(cli["prof"], "load", return_value=profile), \
             mock.patch.object(cli["ai"], "backend", return_value="api"), \
             mock.patch.dict(cli["CFG"]["search"], {"keywords": [], "location": ""}), \
             mock.patch.object(google_jobs, "apply", return_value=0) as apply:
            cli["main"](["apply", "google", "Java Developer,Backend Engineer", "time-60min",
                         "-n", "40", "--dry-run"])

        self.assertEqual(apply.call_args.args[:4], (
            profile, ["Java Developer", "Backend Engineer"], "Delhi", 40,
        ))
        self.assertEqual(apply.call_args.kwargs, {"dry_run": True, "posted": "1h"})

    def test_linkedin_apply_uses_profile_roles_when_search_keywords_are_empty(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_cli")
        profile = {
            "headline": "Data Engineer",
            "experience": [{"title": "Analytics Engineer"}],
        }
        session = mock.MagicMock()
        session.__enter__.return_value = (None, None, None)

        with mock.patch.object(cli["prof"], "load", return_value=profile), \
             mock.patch.object(cli["ai"], "backend", return_value="api"), \
             mock.patch.dict(cli["CFG"]["search"], {"keywords": [], "location": ""}), \
             mock.patch("jobbot.browser.session", return_value=session), \
             mock.patch("jobbot.platforms.linkedin.apply", return_value=0) as apply:
            cli["main"](["apply", "linkedin", "--dry-run", "-n", "1"])

        self.assertEqual(apply.call_args.args[3], ["Data Engineer", "Analytics Engineer"])

    def test_linkedin_apply_defaults_to_dry_run_and_live_requires_flag(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_cli")
        session = mock.MagicMock()
        session.__enter__.return_value = (None, None, None)

        with mock.patch.object(cli["prof"], "load", return_value={"headline": "Engineer"}), \
             mock.patch.object(cli["ai"], "backend", return_value="api"), \
             mock.patch.dict(cli["CFG"], {"answers": []}), \
             mock.patch("jobbot.browser.session", return_value=session), \
             mock.patch("jobbot.platforms.linkedin.apply", return_value=0) as apply, \
             mock.patch.object(cli["tracker"], "write_run_summary"):
            cli["main"](["apply", "linkedin", "-n", "1"])
            self.assertTrue(apply.call_args.kwargs["dry_run"])

            cli["main"](["apply", "linkedin", "--live", "-n", "1"])
            self.assertFalse(apply.call_args.kwargs["dry_run"])

    def test_build_accepts_a_job_url(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_cli")
        received = []

        with mock.patch.dict(cli["main"].__globals__, {"cmd_build": received.append}):
            cli["main"](["build", "--url", "https://wellfound.com/jobs/5387848-software-engineer"])

        self.assertEqual(received[0].url, "https://wellfound.com/jobs/5387848-software-engineer")

    def test_build_url_tailors_resume_from_the_extracted_job_description(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_cli")
        profile = {"headline": "Software Engineer"}
        details = {
            "title": "Software Engineer",
            "company": "Acme",
            "url": "https://jobs.example.com/role",
            "jd": "Build software services and APIs. " * 4,
        }
        report = {"score": 90}

        with tempfile.TemporaryDirectory() as temp:
            resume_pdf = Path(temp) / "resume.pdf"
            with mock.patch.dict(cli["main"].__globals__, {"report_table": mock.Mock()}), \
                 mock.patch.object(cli["prof"], "load", return_value=profile), \
                 mock.patch.object(cli["jobpage"], "extract", return_value=details), \
                 mock.patch.object(cli["tailor"], "tailor", return_value=({"headline": "Software Engineer"}, report)) as tailor_resume, \
                 mock.patch.object(cli["coverletter"], "write", return_value={"body": "Cover letter"}), \
                 mock.patch.object(cli["render"], "save", return_value=resume_pdf), \
                 mock.patch.object(cli["render"], "save_cover_letter", return_value=resume_pdf.with_name("resume-cover.pdf")), \
                 mock.patch.object(cli["render"], "slug", return_value="Acme_Software_Engineer"), \
                 mock.patch.object(cli["tracker"], "record") as record_job, \
                 mock.patch.object(cli["console"], "status") as status:
                status.return_value.__enter__.return_value = None
                cli["cmd_build"](SimpleNamespace(url=details["url"], role=""))

            tailor_resume.assert_called_once_with(profile, details["jd"], details["title"], details["company"])
            self.assertTrue(resume_pdf.with_suffix(".json").is_file())
            record_job.assert_called_once()
            record_args = record_job.call_args.args
            self.assertEqual(record_args[:8],
                ("manual", details["url"], details["title"], details["company"],
                 details["url"], "apply_manually", report["score"], resume_pdf))

    def test_tailor_url_records_resume_for_manual_follow_up(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_cli")
        url = "https://jobs.example.com/role"
        session = mock.MagicMock()
        page = mock.MagicMock()
        page.title.return_value = "Software Engineer at Acme"
        page.url = url
        page.inner_text.return_value = "A job description"
        session.__enter__.return_value = (None, None, page)
        resume_path = Path("resume.pdf")
        report = {"score": 88}

        with mock.patch.object(cli["prof"], "load", return_value={"headline": "Engineer"}), \
             mock.patch("jobbot.browser.session", return_value=session), \
             mock.patch.dict(cli["main"].__globals__, {
                 "tailored_resume": mock.Mock(return_value=(resume_path, report)),
             }), \
             mock.patch.object(cli["tracker"], "record") as record_job:
            cli["cmd_tailor"](
                SimpleNamespace(url=url, title="", company="Acme", jd=None)
            )

        record_job.assert_called_once_with(
            "manual", url, "Software Engineer at Acme", "Acme", url,
            "apply_manually", report["score"], resume_path,
            "Resume tailored from job URL; apply manually.",
        )

    def test_google_dry_run_records_discovered_job(self):
        job = {
            "id": "google-1",
            "title": "Software Engineer",
            "company": "Acme",
            "location": "Remote",
            "url": "https://jobs.example.com/role",
        }

        with mock.patch.dict(google_jobs.CFG["search"], {"google_jobs_provider": "direct"}), \
             mock.patch.object(google_jobs, "search_locations", return_value=["Remote"]), \
             mock.patch.object(google_jobs.public_search, "google_search", return_value=[job]), \
             mock.patch.object(google_jobs.tracker, "record") as record_job:
            count = google_jobs.apply({"skills": []}, ["Software Engineer"], "Remote", 1, dry_run=True)

        self.assertEqual(count, 1)
        record_job.assert_called_once_with(
            "google", "google-1", "Software Engineer", "Acme", job["url"],
            "dry_run", note="Discovered via Google Jobs; no resume generated.",
        )

    def test_google_limit_counts_jobs_checked_even_when_none_are_prepared(self):
        jobs = [
            {
                "id": f"google-{index}",
                "title": f"Software Engineer {index}",
                "company": "Acme",
                "location": "Remote",
                "url": f"https://jobs.example.com/role-{index}",
            }
            for index in range(12)
        ]

        with mock.patch.dict(google_jobs.CFG["search"], {"google_jobs_provider": "direct"}), \
             mock.patch.object(google_jobs, "search_locations", return_value=["Remote"]), \
             mock.patch.object(google_jobs.public_search, "google_search", return_value=iter(jobs)), \
             mock.patch.object(google_jobs.jobpage, "extract", side_effect=RuntimeError("blocked")), \
             mock.patch.object(google_jobs.tracker, "record") as record_job:
            count = google_jobs.apply({"skills": []}, ["Software Engineer"], "Remote", 10)

        self.assertEqual(count, 10)
        self.assertEqual(record_job.call_count, 10)
        self.assertEqual(
            [call.args[1] for call in record_job.call_args_list],
            [f"google-{index}" for index in range(10)],
        )

    def test_google_live_mode_is_rejected(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_cli")

        with self.assertRaises(SystemExit) as error:
            cli["main"](["apply", "google", "--live"])

        self.assertIn("does not submit applications", str(error.exception))

    def test_google_apply_rejects_job_urls_as_search_keywords(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_cli")
        url = "https://wellfound.com/jobs/5387848-software-engineer"

        with mock.patch.object(cli["prof"], "load", return_value={}):
            for arguments in (
                ["apply", "google", url],
                ["apply", "google", "--keywords", url],
            ):
                with self.subTest(arguments=arguments), self.assertRaises(SystemExit) as error:
                    cli["main"](arguments)
                self.assertIn("job URL is not a Google Jobs search keyword", str(error.exception))

    def test_google_apply_prepares_and_tracks_manual_application(self):
        profile = {"skills": ["Python"]}
        job = {
            "id": "google-1", "title": "Python Engineer", "company": "Acme Systems",
            "location": "Remote", "url": "https://careers.example.com/jobs/python",
            "jd": "Python services and API development. " * 10,
        }
        report = {
            "score": 91, "keyword_score": 55, "matched": [], "missing_must": [],
            "missing_nice": [], "quantified_pct": 100, "bullets": 0, "ai_tells": [], "gaps": [],
        }

        with tempfile.TemporaryDirectory() as temp:
            resume_pdf = Path(temp) / "resume.pdf"
            cover_pdf = Path(temp) / "cover-letter.pdf"

            def save_resume(*args, **kwargs):
                resume_pdf.touch()
                return resume_pdf

            with mock.patch.dict(google_jobs.CFG["search"], {"google_jobs_provider": "direct"}), \
                 mock.patch.dict(google_jobs.CFG["apply"], {"min_skill_overlap": 1}), \
                 mock.patch.object(google_jobs.public_search, "google_search", return_value=[job]), \
                 mock.patch.object(google_jobs.jobpage, "extract", side_effect=RuntimeError("blocked")), \
                 mock.patch.object(google_jobs.tailor, "search_criteria_gate", return_value=(100, "ok")), \
                 mock.patch.object(google_jobs.ats, "quick_match", return_value=["Python"]), \
                 mock.patch.object(google_jobs.tailor, "fit_check", return_value=(90, "good fit")), \
                 mock.patch.object(google_jobs.tailor, "tailor", return_value=({"headline": "Python Engineer"}, report)), \
                 mock.patch.object(google_jobs.coverletter, "write", return_value="Dear Acme"), \
                 mock.patch.object(google_jobs.render, "save_cover_letter", return_value=cover_pdf) as save_cover, \
                 mock.patch.object(google_jobs.render, "save", side_effect=save_resume), \
                 mock.patch.object(google_jobs, "report_table"), \
                 mock.patch.object(google_jobs.tracker, "record") as record:
                count = google_jobs.apply(profile, ["Python Engineer"], "Remote", 1)

            self.assertEqual(count, 1)
            args = record.call_args.args
            self.assertEqual(args[:7], (
                "google", "google-1", "Python Engineer", "Acme Systems",
                "https://careers.example.com/jobs/python", "apply_manually", 91,
            ))
            self.assertEqual(Path(args[7]), resume_pdf)
            metadata = json.loads(resume_pdf.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertEqual(metadata["job"]["location"], "Remote")
            self.assertEqual(metadata["cover_letter"], "Dear Acme")
            self.assertEqual(metadata["cover_letter_pdf"], str(cover_pdf))
            self.assertIn(str(cover_pdf), args[8])
            save_cover.assert_called_once_with("Dear Acme", "Acme_Systems_Python_Engineer")

    def test_google_apply_prints_search_urls(self):
        def search(*args, **kwargs):
            kwargs["on_query"]("https://www.google.com/search?q=Java+Developer&udm=8")
            return iter(())

        with mock.patch.dict(google_jobs.CFG["search"], {"google_jobs_provider": "direct"}), \
             mock.patch.object(google_jobs.public_search, "google_search", side_effect=search), \
             mock.patch.object(google_jobs.console, "print") as print_output:
            google_jobs.apply({"skills": []}, ["Java Developer"], "Delhi", 1, dry_run=True)

        self.assertTrue(any(
            "Google search URL:" in str(call.args[0])
            and "https://www.google.com/search?q=Java+Developer&udm=8" in str(call.args[0])
            for call in print_output.call_args_list
        ))

    def test_google_apply_selects_configured_serpapi_provider(self):
        with mock.patch.dict(google_jobs.CFG["search"], {
            "google_jobs_provider": "serpapi",
            "google_jobs_api_key": "test-key",
        }), mock.patch.object(
            google_jobs.public_search, "google_jobs_api_search", return_value=[],
        ) as api_search, mock.patch.object(
            google_jobs.public_search, "google_search",
        ) as direct_search:
            count = google_jobs.apply({"skills": []}, ["Java Developer"], "Delhi", 1, dry_run=True)

        self.assertEqual(count, 0)
        self.assertEqual(
            [call.args[1] for call in api_search.call_args_list],
            ["Delhi", "Remote"],
        )
        self.assertTrue(all(call.args[0] == ["Java Developer"] for call in api_search.call_args_list))
        self.assertEqual(api_search.call_args.kwargs["api_key"], "test-key")
        direct_search.assert_not_called()

    def test_google_searches_home_authorized_countries_and_remote(self):
        with mock.patch.dict(google_jobs.CFG["search"], {"google_jobs_provider": "direct"}), \
             mock.patch.dict(google_jobs.CFG, {
                 "country": {
                     "home_country": "India",
                     "search_outside_home_country": True,
                     "outside_home_work_modes": ["remote"],
                 },
                 "visa": {"countries": ["US"]},
             }), mock.patch.object(
                 google_jobs.public_search, "google_search", return_value=[],
             ) as search:
            google_jobs.apply({"skills": []}, ["Java Developer"], "", 1, dry_run=True)

        self.assertEqual([call.args[1] for call in search.call_args_list], ["India", "US", "Remote"])

    def test_apply_command_accepts_google_source_and_limit(self):
        cli_path = Path(__file__).resolve().parents[1] / "jobbot.py"
        cli = runpy.run_path(str(cli_path), run_name="jobbot_cli")
        captured = []

        def capture(args):
            captured.append(args)

        with mock.patch.dict(cli["main"].__globals__, {"cmd_apply": capture}):
            cli["main"](["apply", "google", "-n", "5"])
        self.assertEqual(captured[0].platform, "google")
        self.assertEqual(captured[0].limit, 5)


if __name__ == "__main__":
    unittest.main()