import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dotenv import dotenv_values
import yaml

from jobbot import config


class TestSplitSettings(unittest.TestCase):
    def test_legacy_config_is_split_and_loaded_from_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            settings = root / "settings"
            settings.mkdir()
            (root / "config.example.yaml").write_text(
                yaml.safe_dump({
                    "ai": {"api_model": ""},
                    "contact": {"name": "", "links": []},
                    "resume": {"target_role": ""},
                    "search": {"keywords": [], "max_required_experience_years": 1},
                    "country": {"home_country": "", "search_outside_home_country": True},
                    "visa": {"countries": []},
                    "apply": {"max_per_run": 5},
                    "answers": [],
                }),
                encoding="utf-8",
            )
            (settings / "config.yaml").write_text(
                yaml.safe_dump({
                    "ai": {"api_model": "local-model"},
                    "contact": {
                        "name": "Test Candidate", "location": "Accra, Ghana",
                        "links": ["example.com"],
                    },
                    "search": {"keywords": ["Graduate Developer"]},
                    "visa": {"countries": ["Australia"]},
                }),
                encoding="utf-8",
            )

            with mock.patch.object(config, "ROOT", root), \
                 mock.patch.object(config, "SETTINGS", settings):
                config.initialize_settings()
                loaded = config.load()

            self.assertFalse((settings / "config.yaml").exists())
            self.assertEqual(loaded["ai"]["api_model"], "local-model")
            self.assertEqual(loaded["contact"]["links"], ["example.com"])
            self.assertEqual(loaded["search"]["keywords"], ["Graduate Developer"])
            self.assertEqual(loaded["visa"]["countries"], ["Australia"])
            self.assertEqual(loaded["country"]["home_country"], "Ghana")
            self.assertTrue((settings / "personal-details.yaml").exists())
            self.assertTrue((settings / "job-search.yaml").exists())
            for name in config.CONFIG_PARTS:
                self.assertTrue((settings / name).is_file(), name)

    def test_dotenv_credentials_override_yaml_at_runtime(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            settings = root / "settings"
            settings.mkdir()
            (root / ".env").write_text(
                'AI_API_KEY="env#token"\nAI_API_BASE=https://env.example/v1\n'
                'SERPAPI_API_KEY=serp-env-token\n',
                encoding="utf-8",
            )
            (root / "config.example.yaml").write_text(
                yaml.safe_dump({
                    "ai": {"api_key": "yaml-token", "api_base": "https://yaml.example/v1"},
                    "search": {"google_jobs_api_key": "yaml-serp-token"},
                }),
                encoding="utf-8",
            )

            with mock.patch.dict(os.environ, {}, clear=True), \
                 mock.patch.object(config, "ROOT", root), \
                 mock.patch.object(config, "SETTINGS", settings):
                loaded = config.load()

            self.assertEqual(loaded["ai"]["api_key"], "env#token")
            self.assertEqual(loaded["ai"]["api_base"], "https://env.example/v1")
            self.assertEqual(loaded["search"]["google_jobs_api_key"], "serp-env-token")

    def test_initialize_migrates_api_keys_out_of_settings_yaml(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            settings = root / "settings"
            settings.mkdir()
            (root / "config.example.yaml").write_text(
                yaml.safe_dump({
                    "ai": {"api_key": "", "api_model": "local-model"},
                    "search": {"google_jobs_api_key": "", "google_jobs_provider": "serpapi"},
                }),
                encoding="utf-8",
            )
            (settings / "ai.yaml").write_text(
                yaml.safe_dump({"ai": {"api_key": "private-ai-token", "api_model": "model"}}),
                encoding="utf-8",
            )
            (settings / "job-search.yaml").write_text(
                yaml.safe_dump({"search": {"google_jobs_api_key": "private-search-token"}}),
                encoding="utf-8",
            )

            with mock.patch.dict(os.environ, {}, clear=True), \
                 mock.patch.object(config, "ROOT", root), \
                 mock.patch.object(config, "SETTINGS", settings):
                config.initialize_settings()
                loaded = config.load()
                env_values = dotenv_values(root / ".env")
                ai_yaml = yaml.safe_load((settings / "ai.yaml").read_text(encoding="utf-8"))
                search_yaml = yaml.safe_load((settings / "job-search.yaml").read_text(encoding="utf-8"))

            self.assertEqual(env_values["AI_API_KEY"], "private-ai-token")
            self.assertEqual(env_values["SERPAPI_API_KEY"], "private-search-token")
            self.assertNotIn("api_key", ai_yaml["ai"])
            self.assertNotIn("google_jobs_api_key", search_yaml["search"])
            self.assertEqual(loaded["ai"]["api_key"], "private-ai-token")
            self.assertEqual(loaded["search"]["google_jobs_api_key"], "private-search-token")

    def test_search_locations_adds_visa_countries_and_remote_search(self):
        with mock.patch.dict(config.CFG, {
            "country": {"home_country": "India", "search_outside_home_country": True},
            "visa": {"countries": ["US", "Australia"]},
        }):
            self.assertEqual(
                config.search_locations("New Delhi, India"),
                ["New Delhi, India", "US", "Australia", "Remote"],
            )

    def test_search_locations_searches_global_remote_when_no_visa_countries_are_set(self):
        with mock.patch.dict(config.CFG, {
            "country": {
                "home_country": "India",
                "search_outside_home_country": True,
                "outside_home_work_modes": ["remote"],
            },
            "visa": {"countries": []},
        }):
            self.assertEqual(config.search_locations(), ["India", "Remote"])


if __name__ == "__main__":
    unittest.main()
