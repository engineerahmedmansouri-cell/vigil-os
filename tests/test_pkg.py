"""Package changes: the plan is read from apt, and nothing changes without a yes."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from vigil import pkg  # noqa: E402

SAMPLE = """Reading package lists...
The following NEW packages will be installed:
  nmap
0 upgraded, 1 newly installed, 0 to remove and 3 not upgraded.
Inst nmap (7.94+dfsg1-1 Debian:13.0/stable [amd64])
Conf nmap (7.94+dfsg1-1 Debian:13.0/stable [amd64])
"""

SAMPLE_UPGRADE = """Inst curl [7.88.1-10] (7.88.1-10+deb13u1 Debian:13.0/stable [amd64])
Remv oldlib (1.0)
Need to get 1,234 kB of archives.
After this operation, 4,096 kB of additional disk space will be used.
"""


class Plan(unittest.TestCase):
    def test_parse_new_install(self):
        p = pkg.parse_simulation(SAMPLE)
        self.assertEqual(p["install"], ["nmap"])
        self.assertEqual(p["upgrade"], [])
        self.assertEqual(p["remove"], [])

    def test_parse_upgrade_and_remove_and_size(self):
        p = pkg.parse_simulation(SAMPLE_UPGRADE)
        self.assertEqual(p["upgrade"], ["curl"])
        self.assertEqual(p["remove"], ["oldlib"])
        self.assertEqual(p["install"], [])
        self.assertTrue(any("Need to get" in s for s in p["size"]))

    def test_unknown_action_is_refused(self):
        p = pkg.plan("frobnicate", "nmap")
        self.assertFalse(p["ok"])
        self.assertIn("unknown action", p["error"])

    def test_plan_never_changes_anything(self):
        # apt-get -s is a simulation; the function must not shell out to a real change
        p = pkg.plan("install", "this-package-does-not-exist-vigil-test")
        self.assertFalse(p["ok"])  # apt says it cannot find it, and nothing ran
        self.assertIn("error", p)

    def test_apply_without_tty_refuses(self):
        ok, msg = pkg.apply("install", "nmap", assume_yes=False, out=lambda *_: None)
        self.assertFalse(ok)
        self.assertIn("not changed", msg)

    def test_describe_never_invents_numbers(self):
        text = pkg.describe({"ok": True, "action": "install", "package": "x",
                             "install": [], "upgrade": [], "remove": [], "size": []})
        self.assertIn("nothing to change", text)


if __name__ == "__main__":
    unittest.main()
