"""The measurement contract, tested.

Rule: a check either measured something on this machine, or it says UNKNOWN and
prints why. These tests fail if a check ever returns a state outside the four, or
an UNKNOWN with no reason, or a result missing a field the panel draws.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from vigil import checks  # noqa: E402


class CheckContract(unittest.TestCase):
    def test_states_are_the_four(self):
        self.assertEqual(set(checks.STATES) if hasattr(checks, "STATES") else
                         {checks.OK, checks.WARN, checks.FAIL, checks.UNKNOWN},
                         {"ok", "warn", "fail", "unknown"})

    def test_every_check_returns_the_drawn_fields(self):
        for fn in checks.CHECKS:
            r = fn()
            for key in ("id", "title", "state", "detail"):
                self.assertIn(key, r, "%s missing %s" % (fn.__name__, key))
            self.assertIn(r["state"], {checks.OK, checks.WARN, checks.FAIL, checks.UNKNOWN},
                          "%s returned %r" % (fn.__name__, r["state"]))

    def test_unknown_always_has_a_reason(self):
        for r in checks.run_all():
            if r["state"] == checks.UNKNOWN:
                self.assertTrue(r.get("reason", "").strip(),
                                "%s said unknown without a reason" % r["id"])

    def test_run_all_covers_every_check(self):
        self.assertEqual(len(checks.run_all()), len(checks.CHECKS))

    def test_ids_are_unique(self):
        ids = [r["id"] for r in checks.run_all()]
        self.assertEqual(len(ids), len(set(ids)))

    def test_system_info_fields_are_present(self):
        info = checks.system_info()
        for key in ("os", "user", "hostname", "kernel", "uptime"):
            self.assertTrue(str(info.get(key, "")).strip(), "system_info missing %s" % key)


if __name__ == "__main__":
    unittest.main()
