"""The panel's summary line must never call a run clean when something is unmeasured."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from vigil import summary  # noqa: E402


def r(state):
    return {"id": state, "state": state, "title": state, "detail": "", "reason": ""}


class Summary(unittest.TestCase):
    def test_all_ok_is_the_only_clean_result(self):
        s = summary.summarise([r("ok"), r("ok")])
        self.assertTrue(s["clean"])
        self.assertEqual(s["text"], "NO ACTION NEEDED")

    def test_one_ok_and_one_unknown_is_not_clean(self):
        s = summary.summarise([r("ok"), r("unknown")])
        self.assertFalse(s["clean"], "a mixed run must not read as clean")
        self.assertEqual(s["text"], "PARTIALLY MEASURED")
        self.assertNotEqual(s["colour"], summary.GREEN)
        self.assertIn("1 could not be measured", s["sub"])

    def test_one_warn_and_one_unknown_is_not_clean(self):
        s = summary.summarise([r("warn"), r("unknown")])
        self.assertFalse(s["clean"])
        self.assertEqual(s["text"], "ACTION RECOMMENDED")

    def test_all_unknown_is_nothing_measured(self):
        s = summary.summarise([r("unknown"), r("unknown")])
        self.assertFalse(s["clean"])
        self.assertEqual(s["text"], "NOTHING MEASURED")
        self.assertEqual(s["measured"], 0)

    def test_empty_is_not_clean(self):
        s = summary.summarise([])
        self.assertFalse(s["clean"])
        self.assertEqual(s["text"], "NOTHING MEASURED")

    def test_fail_is_never_green(self):
        s = summary.summarise([r("ok"), r("ok"), r("fail")])
        self.assertFalse(s["clean"])
        self.assertNotEqual(s["colour"], summary.GREEN)


if __name__ == "__main__":
    unittest.main()
