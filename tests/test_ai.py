import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from jobbot import ai
from jobbot import browser
from jobbot import render
from jobbot import tailor
from jobbot import tracker


class TestAiOllama(unittest.TestCase):
    model = "test-local-model"

    def setUp(self):
        self.ai_settings = mock.patch.dict(ai.CFG["ai"], {"ollama_model": self.model})
        self.ai_settings.start()
        self.addCleanup(self.ai_settings.stop)

    def test_ollama_command_uses_prompt_as_argument(self):
        argv, stdin = ai._command("ollama", "hello world")
        self.assertEqual(argv, ["ollama", "run", self.model, "hello world"])
        self.assertIsNone(stdin)

    def test_ask_uses_non_interactive_ollama_invocation(self):
        model = self.model
        completed = subprocess.CompletedProcess(
            args=["ollama", "run", model, "hello world"],
            returncode=0,
            stdout="response",
            stderr="",
        )

        with mock.patch.object(ai, "backend", return_value="ollama"), \
             mock.patch.object(ai.shutil, "which", side_effect=lambda p: p), \
             mock.patch.object(ai.subprocess, "run", return_value=completed) as run_mock:
            self.assertEqual(ai.ask("hello world"), "response")

        run_mock.assert_called_once()
        argv = run_mock.call_args[0][0]
        self.assertEqual(argv, ["ollama", "run", model, "hello world"])
        self.assertIsNone(run_mock.call_args.kwargs["input"])

    def test_ask_fails_with_actionable_ollama_model_error(self):
        proc = subprocess.CompletedProcess(
            args=["ollama", "show", self.model],
            returncode=1,
            stdout="",
            stderr="model not found",
        )

        with mock.patch.object(ai, "backend", return_value="ollama"), \
             mock.patch.object(ai, "_command", return_value=(['ollama', 'run', self.model, 'hello world'], None)), \
             mock.patch.object(ai.shutil, "which", side_effect=lambda p: p), \
             mock.patch.object(ai.subprocess, "run", return_value=proc) as run_mock:
            with self.assertRaisesRegex(SystemExit, r"ollama pull|ai\.ollama_model|switch backends"):
                ai.ask("hello world")

        self.assertEqual(run_mock.call_count, 1)

    def test_ask_fails_with_actionable_ollama_timeout_error(self):
        with mock.patch.object(ai, "backend", return_value="ollama"), \
             mock.patch.object(ai, "_command", return_value=(['ollama', 'run', self.model, 'hello world'], None)), \
             mock.patch.object(ai.shutil, "which", side_effect=lambda p: p), \
             mock.patch.object(ai.subprocess, "run", side_effect=subprocess.TimeoutExpired(cmd=['ollama', 'run', self.model], timeout=300)):
            with self.assertRaisesRegex(SystemExit, r"timed out|local model|switch backends"):
                ai.ask("hello world")

    def test_ask_fails_with_actionable_claude_credit_error(self):
        proc = subprocess.CompletedProcess(
            args=['claude', '-p', 'hello world'],
            returncode=1,
            stdout='',
            stderr='Credit balance is too low',
        )

        with mock.patch.object(ai, "backend", return_value="claude"), \
             mock.patch.object(ai, "_command", return_value=(['claude', '-p', 'hello world'], 'hello world')), \
             mock.patch.object(ai.shutil, "which", side_effect=lambda p: p), \
             mock.patch.object(ai.subprocess, "run", return_value=proc):
            with self.assertRaisesRegex(SystemExit, r"Claude.*credits|ai\.backend|ollama|gemini|codex"):
                ai.ask("hello world")

    def test_ask_uses_openai_compatible_api_backend(self):
        response = {
            "choices": [{"message": {"content": "ok"}}]
        }
        fake = mock.Mock()
        fake.__enter__ = mock.Mock(return_value=fake)
        fake.__exit__ = mock.Mock(return_value=None)
        fake.read = mock.Mock(return_value=json.dumps(response).encode("utf-8"))

        with mock.patch.object(ai, "backend", return_value="api"), \
             mock.patch.object(ai, "_api_cfg", return_value={
                 "api_key": "test-key",
                 "api_base": "https://api.example.com/v1",
                 "api_model": "configured-test-model",
             }), \
             mock.patch.object(ai.urllib.request, "urlopen", return_value=fake) as urlopen:
            self.assertEqual(ai.ask("hello world"), "ok")

        urlopen.assert_called_once()


class TestBrowser(unittest.TestCase):
    def test_chrome_profiles_missing_profile_dir_returns_empty(self):
        with mock.patch.object(browser, "CHROME_DIR", Path("/definitely/missing/chrome")):
            self.assertEqual(browser.chrome_profiles(), [])

    def test_session_reports_locked_profile_actionably(self):
        class FakeSyncPlaywright:
            def __enter__(self):
                return self
            def __exit__(self, exc_type, exc, tb):
                return False
            class chromium:
                @staticmethod
                def launch_persistent_context(*args, **kwargs):
                    raise RuntimeError("Opening in existing browser session. This usually means that the profile is already in use by another instance of Chromium.")

        with mock.patch.object(browser, "CFG", {"apply": {"headless": False}}), \
             mock.patch.object(browser, "sync_playwright", return_value=FakeSyncPlaywright()):
            with self.assertRaisesRegex(SystemExit, r"Close all Chrome|Chromium|browser session|kill"):
                with browser.session():
                    pass


class TestExperienceGate(unittest.TestCase):
    def test_rejects_jobs_above_configured_experience_limit(self):
        profile = {"headline": "Java Backend Developer", "experience": [], "skills": ["Java", "Spring Boot"]}
        with mock.patch.dict(tailor.CFG["search"], {
            "min_required_experience_years": 0,
            "max_required_experience_years": 2,
        }):
            jd = "We need a Java Developer with 5+ years of experience in Spring Boot and Kafka."
            self.assertEqual(tailor.experience_gate(profile, jd), (0, "requires 5+ years"))

    def test_fresher_limit_rejects_requirements_over_one_year(self):
        with mock.patch.dict(tailor.CFG["search"], {
            "min_required_experience_years": 0,
            "max_required_experience_years": 1,
        }):
            for jd in ("2+ years of experience", "1-3 years of experience",
                       "more than 1 year of experience", "over 1 year experience"):
                with self.subTest(jd=jd):
                    self.assertEqual(tailor.experience_gate({}, jd)[0], 0)
            self.assertEqual(
                tailor.experience_gate({}, "Freshers or candidates with up to 1 year of experience.")[0],
                100,
            )
            self.assertEqual(
                tailor.experience_gate({}, "No more than 1 year of experience required.")[0],
                100,
            )

    def test_fresher_summary_does_not_keep_ai_generated_years_claim(self):
        profile = {
            "headline": "Java Backend Developer (Fresher)",
            "summary": "Java Backend Developer (Fresher) with hands-on project experience.",
        }
        resume = {"summary": "Java developer with 3+ years of experience building APIs."}

        self.assertEqual(tailor._fix_contact(resume, profile)["summary"], profile["summary"])

    def test_allows_experience_range_within_configured_limits(self):
        profile = {"headline": "Java Backend Developer", "experience": [], "skills": ["Java", "Spring Boot"]}
        with mock.patch.dict(tailor.CFG["search"], {
            "min_required_experience_years": 0,
            "max_required_experience_years": 2,
        }):
            self.assertEqual(
                tailor.experience_gate(profile, "Freshers or candidates with up to 2 years of experience."),
                (100, "experience requirement within configured range"),
            )
            self.assertEqual(
                tailor.experience_gate(profile, "Java Developer with 0-2 years of experience."),
                (100, "experience requirement within configured range"),
            )

    def test_rejects_range_whose_upper_bound_exceeds_configured_limit(self):
        with mock.patch.dict(tailor.CFG["search"], {
            "min_required_experience_years": 0,
            "max_required_experience_years": 2,
        }):
            self.assertEqual(
                tailor.experience_gate({}, "Java Developer with 2-5 years of experience."),
                (0, "experience range exceeds 2 years"),
            )
            self.assertEqual(
                tailor.experience_gate({}, "Java Developer with 1 to 3 years of experience."),
                (0, "experience range exceeds 2 years"),
            )

    def test_detects_years_apostrophe_experience(self):
        with mock.patch.dict(tailor.CFG["search"], {
            "min_required_experience_years": 0,
            "max_required_experience_years": 2,
        }):
            self.assertEqual(
                tailor.experience_gate({}, "Seeking a Java developer with 7 years' experience."),
                (0, "requires 7 years"),
            )

    def test_rejects_three_year_experience_in_common_wordings(self):
        examples = (
            "3 years of relevant experience preferred",
            "3 yrs exp",
            "3 years of professional experience",
            "Experience: 3 years",
            "At least 3 years of work experience",
            "3+ years' experience",
        )
        with mock.patch.dict(tailor.CFG["search"], {
            "min_required_experience_years": 0,
            "max_required_experience_years": 2,
        }):
            for jd in examples:
                with self.subTest(jd=jd):
                    self.assertEqual(tailor.experience_gate({}, jd)[0], 0)

    def test_uses_configured_experience_limit(self):
        with mock.patch.dict(tailor.CFG["search"], {
            "min_required_experience_years": 0,
            "max_required_experience_years": 5,
        }):
            self.assertEqual(
                tailor.experience_gate({}, "Requires 5 years experience with Java."),
                (100, "experience requirement within configured range"),
            )

    def test_uses_configured_minimum_experience_limit(self):
        with mock.patch.dict(tailor.CFG["search"], {
            "min_required_experience_years": 1,
            "max_required_experience_years": 2,
        }):
            self.assertEqual(
                tailor.experience_gate({}, "Requires 0-1 years of experience."),
                (0, "requires at least 0 years"),
            )
            self.assertEqual(
                tailor.experience_gate({}, "Entry-level role with no experience requirement."),
                (0, "experience requirement not found"),
            )

    def test_search_criteria_includes_and_excludes_configured_skills(self):
        settings = {
            "min_required_experience_years": 0,
            "max_required_experience_years": 2,
            "required_skills_any": ["Java", "React"],
            "exclude_skills": ["Angular", "C#"],
        }
        with mock.patch.dict(tailor.CFG["search"], settings):
            self.assertEqual(
                tailor.search_criteria_gate("Java Developer", "Entry-level role"),
                (100, "no experience requirement found"),
            )
            self.assertEqual(tailor.search_criteria_gate("Developer", "React and Angular role"), (0, "excluded skill: Angular"))
            self.assertEqual(tailor.search_criteria_gate("Developer", "C# backend role"), (0, "excluded skill: C#"))
            self.assertEqual(tailor.search_criteria_gate("Python Developer", "Entry-level role")[0], 0)


class TestProjectDescriptions(unittest.TestCase):
    def test_fills_missing_project_bullets_with_purpose_stack_and_impact(self):
        profile = {
            "projects": [{
                "name": "Booking App",
                "tech": ["Spring Boot", "PostgreSQL"],
                "details": [
                    "Built a booking app for short-term stays.",
                    "Created REST APIs using Spring Boot and PostgreSQL.",
                    "Improving connection lookup speed by 40%.",
                ],
            }]
        }
        resume = {"projects": [{"name": "Booking App", "tech": ["Spring Boot", "PostgreSQL"], "bullets": []}]}

        tailor._ensure_project_bullets(resume, profile)

        bullets = resume["projects"][0]["bullets"]
        self.assertEqual(len(bullets), 3)
        self.assertIn("booking app", bullets[0].lower())
        self.assertIn("Spring Boot", bullets[1])
        self.assertIn("PostgreSQL", bullets[1])
        self.assertTrue(bullets[2].startswith("Improved"))
        self.assertIn("40%", bullets[2])


class TestRunArtifacts(unittest.TestCase):
    def test_render_save_uses_short_company_timestamp_names(self):
        resume = {"name": "Manish Kumar", "experience": []}

        def fake_pdf(_pw, _resume, path):
            path.write_bytes(b"fake pdf")
            return "<html>ok</html>"

        with tempfile.TemporaryDirectory() as temp:
            with mock.patch.object(render, "OUT", Path(temp)), \
                 mock.patch.object(render, "_pdf", side_effect=fake_pdf), \
                 mock.patch.object(render.ats, "resume_text", return_value="resume text"):
                pdf_path = render.save(resume, "Example Very Long Company Name Incorporated", pw=mock.Mock())
                another_pdf_path = render.save(resume, "Example Very Long Company Name Incorporated", pw=mock.Mock())
            self.assertTrue(pdf_path.exists())
            self.assertEqual(pdf_path.parent, Path(temp))
            self.assertLessEqual(len(pdf_path.name), 45)
            self.assertTrue(pdf_path.name.startswith("Example_Very_Long_"))
            self.assertNotIn("Manish", pdf_path.name)
            self.assertNotEqual(pdf_path.name, another_pdf_path.name)
            self.assertTrue(all(len(path.name) <= 45 for path in Path(temp).iterdir()))
            self.assertTrue(any(path.suffix == ".html" and len(path.name) == 45
                                for path in Path(temp).iterdir()))

    def test_tracker_write_run_summary_creates_timestamped_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with mock.patch.object(tracker, "DATA", tmp_path), \
                 mock.patch.object(tracker, "RUNS_DIR", tmp_path / "runs"):
                tracker.RUNS_DIR.mkdir(exist_ok=True)
                tracker.write_run_summary("linkedin", submitted=2, dry_run=True, limit=3)
                runs = list((tmp_path / "runs").glob("linkedin_*_summary.csv"))
            self.assertEqual(len(runs), 1)
            self.assertTrue(runs[0].exists())
            self.assertIn("linkedin_", runs[0].name)


class TestFormfillResumeUpload(unittest.TestCase):
    def test_chooses_resume_file_input_over_cover_letter(self):
        files = [
            {"label": "Cover letter", "name": "cover_letter", "type": "file"},
            {"label": "Upload resume", "name": "resume", "type": "file"},
        ]
        self.assertLess(formfill._resume_file_rank(files[0], files), 0)
        self.assertGreater(formfill._resume_file_rank(files[1], files), 0)

    def test_uses_single_file_input_as_fallback(self):
        files = [{"label": "Portfolio", "name": "portfolio", "type": "file"}]
        self.assertGreater(formfill._resume_file_rank(files[0], files), 0)

    def test_uses_first_file_when_no_resume_hint_exists(self):
        files = [
            {"label": "Attachment 1", "name": "upload_1", "type": "file"},
            {"label": "Attachment 2", "name": "upload_2", "type": "file"},
        ]
        self.assertEqual(formfill._resume_file_rank(files[0], files), 1)
        self.assertEqual(formfill._resume_file_rank(files[1], files), 0)


from jobbot import formfill


if __name__ == "__main__":
    unittest.main()
