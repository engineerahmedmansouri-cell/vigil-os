"""The stop record: what the bar says when a tool was stopped.

The guard writes one JSON line; the panel turns it into a sentence. Both halves
are tested here, because a person reading "Stopped: ..." has to be able to trust
it: a wrong time, a wrong tool or a made-up size would be worse than silence.
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from vigil import contain  # noqa: E402


class LastKill(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.env = mock.patch.dict(os.environ, {"XDG_RUNTIME_DIR": self.tmp})
        self.env.start()
        self.path = os.path.join(self.tmp, contain.RECORD_NAME)

    def tearDown(self):
        self.env.stop()

    def write(self, *lines):
        with open(self.path, "w", encoding="utf-8") as fh:
            for ln in lines:
                fh.write(ln + "\n")

    def test_no_file_is_no_record(self):
        self.assertIsNone(contain.last_kill())

    def test_empty_file_is_no_record(self):
        self.write()
        self.assertIsNone(contain.last_kill())

    def test_damaged_line_is_no_record_not_an_exception(self):
        self.write('{"tool": "amass", ')      # truncated by a power cut
        self.assertIsNone(contain.last_kill())

    def test_newest_line_wins(self):
        self.write(
            '{"ts":"2026-12-16T10:00:00+00:00","tool":"amass","reason":"oom-kill","peak_bytes":1048576,"limit":"75%"}',
            '{"ts":"2026-12-16T14:03:11+00:00","tool":"vigil-hog","reason":"oom-kill","peak_bytes":1610612736,"limit":"45%"}')
        rec = contain.last_kill()
        self.assertEqual(rec["tool"], "vigil-hog")


class Describe(unittest.TestCase):
    def test_a_record_with_no_peak_says_unknown_rather_than_zero(self):
        # the guard writes null when it could not read a peak; the sentence has
        # to say so instead of claiming the tool used no memory
        line = contain.describe({
            "ts": "2026-12-17T08:47:23+00:00", "tool": "vigil-hog",
            "reason": "signal-15", "peak_bytes": None, "limit": "45%"})
        self.assertIn("peak unknown", line)
        self.assertNotIn("peak 0", line)

    def test_oom_kill_names_tool_time_ceiling_and_peak(self):
        line = contain.describe({
            "ts": "2026-12-16T14:03:11+00:00", "tool": "vigil-hog",
            "reason": "oom-kill", "peak_bytes": 1610612736, "limit": "45%"})
        self.assertIn("vigil-hog", line)
        self.assertIn("14:03", line)
        self.assertIn("45%", line)
        self.assertIn("1.5 GB", line)

    def test_unknown_reason_still_says_something_true(self):
        line = contain.describe({"tool": "dig", "reason": "signal"})
        self.assertIn("dig", line)
        self.assertIn("signal", line)

    def test_no_record_describes_nothing(self):
        self.assertIsNone(contain.describe(None))

    def test_size_is_never_invented(self):
        self.assertEqual(contain.human_size(None), "unknown")
        self.assertEqual(contain.human_size("x"), "unknown")
        self.assertEqual(contain.human_size(0), "unknown")
