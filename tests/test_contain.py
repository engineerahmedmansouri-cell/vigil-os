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


class TheGuardFindsTheCgroupItMeasures(unittest.TestCase):
    """A sampler that cannot find the cgroup reports an unknown peak.

    Boot test 33 killed a hog at exactly the 25% ceiling - the kernel's own OOM
    report names the cgroup it died in - and the guard still recorded
    peak_bytes null, because the fallback path it searched had one slice level
    where the real tree had two. The lookup searches for the unit's own
    directory name now, which cannot be off by a level, and this test pins that
    so a future tidy-up does not put a wildcard back in the path.
    """

    def setUp(self):
        self.path = os.path.join(ROOT, "configs", "desktop", "usr", "local",
                                 "bin", "vigil-guard")
        with open(self.path) as fh:
            self.script = fh.read()

    def test_it_searches_the_tree_for_the_unit_name(self):
        self.assertIn('find /sys/fs/cgroup', self.script)
        self.assertIn('-name "$unit.scope"', self.script)

    def test_it_does_not_guess_the_slice_nesting(self):
        self.assertNotIn('*/vigil-tools.slice/', self.script)

    def test_a_missing_peak_says_why(self):
        self.assertIn("no memory samples were taken", self.script)
        self.assertIn("the lookup asked systemd and got", self.script)

    def test_the_kernels_own_kill_count_decides_the_reason(self):
        # boot test 33: the cgroup's memory.events said oom_kill, and the record
        # still said signal-15 because that is what the scope's shell reported
        self.assertIn('memory.events', self.script)
        self.assertIn('result="oom-kill"', self.script)

    def test_the_scope_itself_reports_what_the_cgroup_saw(self):
        # the scope's own shell is inside the cgroup and survives the tool, so it
        # can read memory.peak and memory.events at the moment the cgroup is
        # about to be released - which is the only way to catch an oom_kill that
        # lands between two samples
        self.assertIn('scope_probe', self.script)
        self.assertIn('memory.events', self.script)
        self.assertIn('oom_kill=', self.script)
