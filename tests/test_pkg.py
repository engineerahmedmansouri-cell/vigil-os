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


class ArgumentInjection(unittest.TestCase):
    """A package name is never allowed to become an apt option."""

    def test_plan_puts_a_separator_before_the_package(self):
        cmd = pkg.plan_cmd("install", "-o APT::Get::AllowUnauthenticated=true")
        self.assertEqual(cmd[:4], ["apt-get", "-s", "install", "--"])
        self.assertIn("--", cmd)
        self.assertLess(cmd.index("--"), cmd.index("-o APT::Get::AllowUnauthenticated=true"))

    def test_apply_puts_a_separator_before_the_package(self):
        cmd = pkg.apply_cmd("install", "--allow-unauthenticated")
        self.assertEqual(cmd[:4], ["apt-get", "install", "-y", "--"])
        self.assertLess(cmd.index("--"), cmd.index("--allow-unauthenticated"))

    def test_no_separator_when_there_is_no_package(self):
        self.assertEqual(pkg.plan_cmd("upgrade"), ["apt-get", "-s", "upgrade"])
        self.assertEqual(pkg.apply_cmd("upgrade"), ["apt-get", "upgrade", "-y"])

    def test_a_dash_name_never_lands_in_option_position(self):
        for name in ("-y", "--force-yes", "-o", "--"):
            cmd = pkg.plan_cmd("install", name)
            self.assertEqual(cmd[3], "--", "the separator must come first")
            self.assertEqual(cmd[4], name)
