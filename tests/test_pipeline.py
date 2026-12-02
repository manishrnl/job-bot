import re
import unittest
from io import StringIO
from unittest import mock

from rich.console import Console

from jobbot import pipeline


class TestConsoleLogs(unittest.TestCase):
    def test_log_has_local_timestamp_and_colorized_level(self):
        output = StringIO()
        console = Console(file=output, force_terminal=True, color_system="standard", width=120)

        with mock.patch.object(pipeline, "console", console):
            pipeline.log("SUCCESS", "APPLIED")
            pipeline.log("SKIP", "not eligible")

        text = output.getvalue()
        self.assertRegex(text, r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")
        self.assertIn("SUCCESS", text)
        self.assertIn("SKIP", text)
        self.assertIn("APPLIED", text)
        self.assertIn("not eligible", text)
        self.assertIn("\x1b[", text)
        self.assertNotRegex(text, r"\b(?:GMT|UTC)\b")

    def test_log_message_uses_the_same_color_as_its_level(self):
        console = mock.Mock()
        with mock.patch.object(pipeline, "console", console):
            pipeline.log("WARN", "manual action needed")

        line = console.print.call_args.args[0]
        level_index = line.plain.index("WARN")
        message_index = line.plain.index("manual action needed")
        level_style = next(span.style for span in line.spans
                           if span.start <= level_index < span.end)
        message_style = next(span.style for span in line.spans
                             if span.start <= message_index < span.end)
        self.assertEqual(level_style, message_style)


if __name__ == "__main__":
    unittest.main()
