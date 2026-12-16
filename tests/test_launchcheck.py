"""READY has to mean "this tool was started once", not "a file is there"."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from vigil import launchcheck  # noqa: E402


class Verdict(unittest.TestCase):
    def rec(self, rows):
        path = os.path.join(tempfile.mkdtemp(), "launch-check.jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
        return launchcheck.load(path)

    def test_no_record_file_falls_back_to_presence_and_says_so(self):
        self.assertIsNone(launchcheck.load("/nonexistent/record.jsonl"))
        state, why = launchcheck.verdict("dig", True, None)
        self.assertEqual(state, launchcheck.READY)
        self.assertIn("presence only", why)

    def test_no_record_file_and_not_installed_is_not_ready(self):
        state, why = launchcheck.verdict("dig", False, None)
        self.assertEqual(state, launchcheck.MISSING)
        self.assertIn("not installed", why)

    def test_a_recorded_launch_is_ready(self):
        rec = self.rec([{"command": "dig", "probe": ["-v"], "state": "ok", "rc": 0,
                         "first_line": "DiG 9.20.30"}])
        state, why = launchcheck.verdict("dig", True, rec)
        self.assertEqual(state, launchcheck.READY)
        self.assertIn("exit 0", why)

    def test_a_failed_launch_is_its_own_state_not_a_missing_tool(self):
        rec = self.rec([{"command": "dig", "probe": ["-v"], "state": "failed", "rc": 127,
                         "first_line": "dig: command not found"}])
        state, why = launchcheck.verdict("dig", True, rec)
        self.assertEqual(state, launchcheck.FAILED)
        self.assertNotEqual(state, launchcheck.MISSING)
        self.assertIn("did not start", why)

    def test_a_recorded_failure_is_not_ready_and_keeps_the_reason(self):
        rec = self.rec([{"command": "dig", "probe": ["-v"], "state": "failed", "rc": 1,
                         "first_line": "error while loading shared libraries: libdns.so"}])
        state, why = launchcheck.verdict("dig", True, rec)
        self.assertEqual(state, launchcheck.FAILED)
        self.assertIn("libdns.so", why)

    def test_a_command_the_build_never_ran_is_not_ready(self):
        rec = self.rec([{"command": "dig", "probe": ["-v"], "state": "ok", "rc": 0,
                         "first_line": "DiG"}])
        state, why = launchcheck.verdict("nmap", True, rec)
        self.assertEqual(state, launchcheck.MISSING)
        self.assertIn("no launch record", why)

    def test_an_empty_record_is_a_real_answer_not_a_missing_file(self):
        rec = self.rec([])
        self.assertEqual(rec, {})
        state, _ = launchcheck.verdict("dig", True, rec)
        self.assertEqual(state, launchcheck.MISSING)

    def test_a_damaged_line_does_not_take_the_others_with_it(self):
        path = os.path.join(tempfile.mkdtemp(), "launch-check.jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('{"command": "dig", "state": "ok", "rc": 0}\n')
            fh.write('{"command": "nmap", ')          # truncated by a killed build
        rec = launchcheck.load(path)
        self.assertEqual(launchcheck.verdict("dig", True, rec)[0], launchcheck.READY)
        self.assertEqual(launchcheck.verdict("nmap", True, rec)[0], launchcheck.MISSING)


class Probe(unittest.TestCase):
    def test_a_missing_tool_is_recorded_as_absent_not_failed(self):
        row = launchcheck.check("definitely-not-a-tool-xyz", {})
        self.assertEqual(row["state"], "absent")
        self.assertIsNone(row["rc"])

    def test_a_real_command_that_answers_its_probe_is_ok(self):
        row = launchcheck.check("true", {"true": []})
        self.assertEqual(row["state"], "ok")
        self.assertEqual(row["rc"], 0)

    def test_a_command_that_cannot_run_is_failed_even_after_the_fallbacks(self):
        # a binary that exists and refuses to run: every probe fails, including
        # the generic fallbacks, so this is a failure and not a bad probe
        d = tempfile.mkdtemp()
        fake = os.path.join(d, "broken-tool")
        with open(fake, "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\nexit 127\n")
        os.chmod(fake, 0o755)
        old = os.environ.get("PATH", "")
        os.environ["PATH"] = d + ":" + old
        try:
            row = launchcheck.check("broken-tool", {})
        finally:
            os.environ["PATH"] = old
        self.assertEqual(row["state"], "failed")
        self.assertEqual(row["rc"], 127)

    def test_a_wrong_probe_is_retried_before_the_tool_is_called_broken(self):
        # `true` rejects -V, --help and -h (it ignores them) but exits 0 on all,
        # so the row is ok; the point is that a probe list that guesses wrong
        # does not turn a working binary into a failure
        row = launchcheck.check("true", {"true": ["--no-such-flag"]})
        self.assertEqual(row["state"], "ok")

    def test_the_probe_default_is_help(self):
        self.assertEqual(launchcheck.probe_for("nmap", {}), ["--help"])
        self.assertEqual(launchcheck.probe_for("dig", {"dig": ["-v"]}), ["-v"])

    def test_first_line_skips_blank_lines(self):
        self.assertEqual(launchcheck.first_line("\n\n  DiG 9.20  \nmore"), "DiG 9.20")
        self.assertEqual(launchcheck.first_line(""), "")


if __name__ == "__main__":
    unittest.main()
