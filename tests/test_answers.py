import tempfile
import unittest
from pathlib import Path
from unittest import mock

from jobbot import answers


class TestExperienceAnswers(unittest.TestCase):
    def test_uses_configured_experience_instead_of_forcing_zero(self):
        config = {"answers": [{"match": ["years of experience"], "answer": "8"}]}
        with mock.patch.object(answers, "CFG", config), \
             mock.patch.object(answers, "_ask_ai") as ask:
            result = answers.answer("Total years of experience", numeric=True)

        self.assertEqual(result, "8")
        ask.assert_not_called()

    def test_blank_configured_answer_uses_profile_ai_not_cached_value(self):
        config = {"answers": [{"match": ["years of experience"], "answer": ""}]}
        question = "Total years of experience"
        cache_key = "total years of experience"
        with mock.patch.object(answers, "CFG", config), \
             mock.patch.object(answers, "_cache", {cache_key: "0"}), \
             mock.patch.object(answers, "_ask_ai", return_value="8") as ask:
            result = answers.answer(question, numeric=True)

        self.assertEqual(result, "8")
        ask.assert_called_once()

    def test_answer_cache_is_scoped_to_candidate_profile(self):
        config = {"answers": []}
        with tempfile.TemporaryDirectory() as temp, \
             mock.patch.object(answers, "CFG", config), \
             mock.patch.object(answers, "_profile", {}), \
             mock.patch.object(answers, "_job", {"title": "", "company": "", "jd": ""}), \
             mock.patch.object(answers, "_cache", {}), \
             mock.patch.object(answers, "CACHE_PATH", Path(temp) / "answers.json"), \
             mock.patch.object(answers, "_ask_ai", side_effect=["Yes", "No"]) as ask:
            answers.set_context({"name": "Candidate A"})
            first = answers.answer("Are you willing to relocate?", options=["Yes", "No"])
            answers.set_context({"name": "Candidate B"})
            second = answers.answer("Are you willing to relocate?", options=["Yes", "No"])

        self.assertEqual((first, second), ("Yes", "No"))
        self.assertEqual(ask.call_count, 2)

    def test_unknown_experience_is_left_blank_instead_of_becoming_zero(self):
        with mock.patch.object(answers, "CFG", {"answers": []}), \
             mock.patch.object(answers.ai, "ask", side_effect=RuntimeError("AI unavailable")):
            result = answers.answer("How many years of experience?", numeric=True)

        self.assertEqual(result, "")

    def test_unknown_yes_no_question_is_not_assumed_true(self):
        with mock.patch.object(answers, "CFG", {"answers": []}), \
             mock.patch.object(answers, "_ask_ai", return_value=""), \
             mock.patch.object(answers, "_cache", {}):
            result = answers.answer("Are you willing to relocate?", options=["Yes", "No"])

        self.assertEqual(result, "")


if __name__ == "__main__":
    unittest.main()
