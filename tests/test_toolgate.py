"""The install gate: adding a tool must never move a base package."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from vigil import toolgate  # noqa: E402

CLEAN = """\
Reading package lists...
Building dependency tree...
The following NEW packages will be installed:
  dnsrecon
Inst dnsrecon (1.2.0-3 Debian:13/stable [all])
Conf dnsrecon (1.2.0-3 Debian:13/stable [all])
"""

MOVES_LIBC = """\
The following packages will be upgraded:
  libc6
Inst libc6 [2.41-12] (2.42-1 kali-rolling [amd64])
Conf libc6 (2.42-1 kali-rolling [amd64])
Inst nmap (7.99 kali-rolling [amd64])
"""

UNRESOLVABLE = """\
Reading package lists...
Building dependency tree...
E: Unable to locate package metasploit-framework
"""

UPGRADE_TOOL_ONLY = """\
Inst whatweb [0.5.5-1] (0.5.5-2 Debian:13/stable [all])
Conf whatweb (0.5.5-2 Debian:13/stable [all])
"""


class Parse(unittest.TestCase):
    def test_a_clean_install_is_read(self):
        inst, up, err = toolgate.parse_simulation(CLEAN)
        self.assertEqual([i[0] for i in inst], ["dnsrecon"])
        self.assertEqual(up, [])
        self.assertEqual(err, [])

    def test_an_upgrade_is_told_apart_from_an_install(self):
        inst, up, err = toolgate.parse_simulation(MOVES_LIBC)
        self.assertEqual([u[0] for u in up], ["libc6"])
        self.assertEqual([i[0] for i in inst], ["nmap"])

    def test_apt_errors_are_kept(self):
        _, _, err = toolgate.parse_simulation(UNRESOLVABLE)
        self.assertEqual(err, ["Unable to locate package metasploit-framework"])


class Verdict(unittest.TestCase):
    def test_a_tool_that_installs_from_trixie_is_allowed(self):
        state, why = toolgate.verdict("dnsrecon", CLEAN, 0)
        self.assertEqual(state, "allowed")
        self.assertIn("Debian", why)

    def test_a_tool_that_would_move_libc_is_refused_and_says_so(self):
        state, why = toolgate.verdict("nmap", MOVES_LIBC, 0)
        self.assertEqual(state, "refused")
        self.assertIn("libc6", why)
        self.assertIn("not installed", why)

    def test_a_base_move_reads_as_a_sentence_a_person_can_follow(self):
        state, why = toolgate.verdict("feroxbuster", MOVES_LIBC, 0,
                                      installed={"libc6": "2.41-12"})
        self.assertEqual(state, "refused")
        self.assertIn("the system's C library (libc6)", why)
        self.assertIn("2.41-12", why)
        self.assertIn("2.42-1", why)
        self.assertNotIn("libc6 [", why)
        self.assertTrue(why.endswith("it is not installed."))

    def test_a_tool_that_cannot_be_resolved_is_refused_with_apt_reason(self):
        state, why = toolgate.verdict("metasploit-framework", UNRESOLVABLE, 100)
        self.assertEqual(state, "refused")
        self.assertIn("Unable to locate package", why)

    def test_upgrading_the_tool_itself_is_not_a_base_move(self):
        state, _ = toolgate.verdict("whatweb", UPGRADE_TOOL_ONLY, 0)
        self.assertEqual(state, "allowed")

    def test_the_kernel_counts_as_a_base_package(self):
        text = "Inst linux-image-amd64 [6.12.1] (6.13.0 kali [amd64])\n"
        state, why = toolgate.verdict("x", text, 0)
        self.assertEqual(state, "refused")
        self.assertIn("linux-image-amd64", why)


class Record(unittest.TestCase):
    def test_the_record_keeps_a_reason_for_every_refusal(self):
        out = os.path.join(tempfile.mkdtemp(), "tool-install.json")
        answers = {"good": (0, CLEAN), "bad": (100, UNRESOLVABLE)}
        rec = toolgate.gate(["good", "bad"], out_path=out,
                            simulate_fn=lambda p: answers[p])
        self.assertEqual(rec["good"]["state"], "allowed")
        self.assertEqual(rec["bad"]["state"], "refused")
        self.assertIn("Unable to locate", rec["bad"]["reason"])
        with open(out, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["bad"]["state"], "refused")

    def test_a_catalogue_pass_keeps_the_vendored_verdicts(self):
        out = os.path.join(tempfile.mkdtemp(), "tool-install.json")
        seed = {"amap": {"state": "allowed", "reason": "vendored from the pinned .deb"}}
        rec = toolgate.gate(["dnsrecon"], out_path=out, seed=seed,
                            simulate_fn=lambda p: (0, CLEAN))
        self.assertIn("amap", rec)
        self.assertEqual(rec["amap"]["reason"], "vendored from the pinned .deb")
        self.assertEqual(rec["dnsrecon"]["state"], "allowed")
        with open(out, encoding="utf-8") as fh:
            self.assertIn("amap", json.load(fh))

    def test_the_reason_reaches_the_screen_helper(self):
        rec = {"metasploit-framework": {"state": "refused",
                                        "reason": "Unable to locate package"}}
        self.assertIn("Unable to locate",
                      toolgate.refusal_reason("metasploit-framework", rec))
        self.assertIsNone(toolgate.refusal_reason("nmap", rec))
        self.assertIsNone(toolgate.refusal_reason("nmap", {}))


if __name__ == "__main__":
    unittest.main()


class RefusalReadsAsASentence(unittest.TestCase):
    """The reason a tool is missing is shown to a person on a row in the
    launcher. Build 49 shipped feroxbuster's reason as the solver block's
    last line ("The following information from --solver 3.0 may provide
    additional context:"), which is not a sentence about the tool."""

    TEXT = """The following packages have unmet dependencies:
 feroxbuster : Depends: libc6 (>= 2.43) but 2.41-12+deb13u6 is to be installed
E: Unable to correct problems, you have held broken packages.
E: The following information from --solver 3.0 may provide additional context:
"""

    def test_unmet_dependency_names_the_library_and_both_versions(self):
        state, why = toolgate.verdict(
            "feroxbuster", self.TEXT, 100, installed={"libc6": "2.41-12+deb13u6"})
        self.assertEqual(state, "refused")
        self.assertIn("2.43 or newer", why)
        self.assertIn("2.41-12+deb13u6", why)
        self.assertNotIn("solver", why)

    def test_a_plain_apt_error_is_kept(self):
        state, why = toolgate.verdict(
            "x", "E: Unable to locate package nosuchtool\n", 100, installed={})
        self.assertEqual(state, "refused")
        self.assertIn("Unable to locate package", why)


class ARootOnlyToolIsNotAMissingTool(unittest.TestCase):
    """iso-20261226-2257: seven installed tools said NOT INSTALLED.

    john, lynis, cryptsetup, arp-scan, netdiscover, hping3 and chkrootkit were
    all on the image. Debian puts their binaries in /usr/sbin, which is not on a
    normal user's PATH, so the menu - which asked PATH and nothing else - called
    them missing. A tool that needs root should say so.
    """

    def setUp(self):
        import tempfile
        from vigil import toolctl
        self.toolctl = toolctl
        self.dir = tempfile.mkdtemp()
        self.sbin = os.path.join(self.dir, "usr", "sbin")
        os.makedirs(self.sbin)
        self.bin = os.path.join(self.dir, "usr", "bin")
        os.makedirs(self.bin)
        for name in ("john", "lynis"):
            p = os.path.join(self.sbin, name)
            with open(p, "w") as fh:
                fh.write("#!/bin/sh\n")
            os.chmod(p, 0o755)
        p = os.path.join(self.bin, "nmap")
        with open(p, "w") as fh:
            fh.write("#!/bin/sh\n")
        os.chmod(p, 0o755)
        self._old = toolctl.ROOT_DIRS
        toolctl.ROOT_DIRS = (self.sbin,)
        self._path = os.environ.get("PATH", "")
        os.environ["PATH"] = self.bin

    def tearDown(self):
        self.toolctl.ROOT_DIRS = self._old
        os.environ["PATH"] = self._path

    def test_a_tool_in_the_user_path_is_ready(self):
        t = {"name": "nmap", "command": "nmap"}
        self.assertTrue(self.toolctl.installed(t))
        self.assertFalse(self.toolctl.needs_root(t))
        self.assertEqual(self.toolctl.binary(t), os.path.join(self.bin, "nmap"))

    def test_a_tool_only_in_sbin_is_root_only_not_missing(self):
        t = {"name": "john", "command": "john"}
        self.assertFalse(self.toolctl.installed(t),
                         "installed() is the PATH question and must stay that way")
        self.assertTrue(self.toolctl.needs_root(t))
        self.assertEqual(self.toolctl.binary(t), os.path.join(self.sbin, "john"))

    def test_a_tool_that_is_nowhere_is_missing(self):
        t = {"name": "metasploit-framework", "command": "msfconsole"}
        self.assertFalse(self.toolctl.needs_root(t))
        self.assertIsNone(self.toolctl.binary(t))

    def test_the_launcher_has_a_state_for_it(self):
        with open(os.path.join(ROOT, "src", "vigil", "launcher.py"), encoding="utf-8") as fh:
            launcher = fh.read()
        self.assertIn('label="ROOT"', launcher)
        self.assertIn("toolctl.needs_root", launcher)
