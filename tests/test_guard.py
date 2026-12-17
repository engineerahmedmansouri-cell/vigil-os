"""The guard: one launch path, a ceiling, and a record when it fires.

What is tested here is our own behaviour - that a scope is asked for with the
limits, and that an oom-killed scope becomes a line the bar can read. systemd's
own enforcement cannot be tested in this environment, so systemd-run and
systemctl are stubs: the test proves the guard asks correctly and reacts
correctly, not that the kernel kills. That distinction is stated rather than
glossed: the real kill is measured by the hog test on a booted image.
"""
import json
import os
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "configs", "desktop", "usr", "local", "bin", "vigil-guard")

STUB_RUN = """#!/bin/sh
# pretend the tool ran and was killed by the kernel inside its cgroup
echo "$@" > "$STUB_LOG"
exit 137
"""

STUB_SYSTEMCTL_NOT_SET = """#!/bin/sh
# what systemd actually answers once the scope's cgroup is released
for a in "$@"; do
    case "$a" in
        Result) echo "oom-kill"; exit 0 ;;
        MemoryPeak) echo "[not set]"; exit 0 ;;
    esac
done
exit 0
"""

STUB_SYSTEMCTL = """#!/bin/sh
# $1 show, $2 unit, then -p Property --value
for a in "$@"; do
    case "$a" in
        Result) echo "oom-kill"; exit 0 ;;
        MemoryPeak) echo "1610612736"; exit 0 ;;
    esac
done
exit 0
"""


class Guard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        for name, body in (("systemd-run", STUB_RUN), ("systemctl", STUB_SYSTEMCTL)):
            path = os.path.join(self.bin, name)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(body)
            os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
        self.log = os.path.join(self.tmp, "argv.txt")
        self.record = os.path.join(self.tmp, "vigil-kills.jsonl")

    def run_guard(self, tool="true", extra_env=None):
        env = {
            "PATH": self.bin + ":/usr/bin:/bin",
            "XDG_RUNTIME_DIR": self.tmp,
            "STUB_LOG": self.log,
            "VIGIL_MEM_HIGH": "40%",
            "VIGIL_MEM_MAX": "45%",
        }
        env.update(extra_env or {})
        return subprocess.run(["/bin/sh", GUARD, tool], input="\n", env=env,
                              capture_output=True, text=True, timeout=60)

    def test_scope_is_asked_for_with_the_ceilings(self):
        self.run_guard()
        with open(self.log, encoding="utf-8") as fh:
            argv = fh.read()
        self.assertIn("--user", argv)
        self.assertIn("--scope", argv)
        self.assertIn("MemoryHigh=40%", argv)
        self.assertIn("MemoryMax=45%", argv)
        self.assertIn("MemorySwapMax=0", argv)
        self.assertIn("--unit=vigil-tool-true-", argv)

    def test_oom_kill_leaves_a_record_naming_the_tool(self):
        out = self.run_guard()
        self.assertEqual(out.returncode, 137)
        self.assertIn("was stopped", out.stdout)
        with open(self.record, encoding="utf-8") as fh:
            rec = json.loads(fh.read().strip().splitlines()[-1])
        self.assertEqual(rec["tool"], "true")
        self.assertEqual(rec["reason"], "oom-kill")
        self.assertEqual(rec["peak_bytes"], 1610612736)
        self.assertEqual(rec["limit"], "45%")

    def test_a_peak_that_could_not_be_read_is_null_not_zero(self):
        # Boot tests 23 to 28 all recorded "peak_bytes":0 for a tool the kernel
        # had just killed at 45% of RAM. The cgroup is released when the scope
        # ends, so MemoryPeak is "[not set]" by the time it is asked for, and the
        # zero that was written to make the line parse is a claim the guard
        # cannot support. A record that says null is honest; a zero is a lie
        # nobody looks at twice.
        with open(os.path.join(self.bin, "systemctl"), "w", encoding="utf-8") as fh:
            fh.write(STUB_SYSTEMCTL_NOT_SET)
        self.run_guard()
        with open(self.record, encoding="utf-8") as fh:
            rec = json.loads(fh.read().strip().splitlines()[-1])
        self.assertEqual(rec["reason"], "oom-kill")
        self.assertIsNone(rec["peak_bytes"],
                          "an unreadable peak has to be null, not 0")

    def test_the_peak_is_sampled_while_the_scope_is_alive(self):
        # the sampler is the fix, so the guard has to start one: a peak read only
        # after the tool is gone is a peak that does not exist
        with open(GUARD, encoding="utf-8") as fh:
            body = fh.read()
        self.assertIn("memory.peak", body)
        self.assertIn("sampler=$!", body)
        self.assertIn('kill "$sampler"', body)

    def test_tools_run_in_their_own_slice_not_the_sessions(self):
        self.run_guard()
        with open(self.log, encoding="utf-8") as fh:
            argv = fh.read()
        self.assertIn("--slice=vigil-tools.slice", argv,
                      "the OOM guard acts on vigil-tools.slice; a tool in user.slice "
                      "means the guard can kill the desktop instead of the tool")

    def test_the_unit_survives_its_exit_so_the_kill_can_be_named(self):
        self.run_guard()
        with open(self.log, encoding="utf-8") as fh:
            argv = fh.read()
        self.assertIn("CollectMode=inactive-or-failed", argv)

    def test_a_signal_death_is_recorded_without_inventing_a_cause(self):
        with open(os.path.join(self.bin, "systemctl"), "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\nexit 0\n")   # unit already gone, no Result
        os.chmod(os.path.join(self.bin, "systemctl"), 0o755)
        out = self.run_guard()
        self.assertEqual(out.returncode, 137)
        self.assertIn("was killed", out.stdout)
        with open(self.record, encoding="utf-8") as fh:
            rec = json.loads(fh.read().strip().splitlines()[-1])
        self.assertEqual(rec["reason"], "signal-9")
        self.assertNotEqual(rec["reason"], "oom-kill",
                            "an unproven cause must not be reported as an OOM kill")

    def test_a_normal_exit_leaves_no_record(self):
        # both stubs have to agree that nothing happened: the old version of
        # this case left systemd-run exiting 137 and only changed systemctl, so
        # it was asserting that the guard ignores the exit status - which is
        # exactly the bug that left four boot tests reporting "stopped: no"
        # about a tool the kernel had killed.
        with open(os.path.join(self.bin, "systemd-run"), "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\necho \"$@\" > \"$STUB_LOG\"\nexit 0\n")
        os.chmod(os.path.join(self.bin, "systemd-run"), 0o755)
        with open(os.path.join(self.bin, "systemctl"), "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\necho success\n")
        os.chmod(os.path.join(self.bin, "systemctl"), 0o755)
        self.run_guard()
        self.assertFalse(os.path.exists(self.record),
                         "a tool that simply exited must not be recorded as stopped")

    def test_it_refuses_anything_that_is_not_a_plain_binary_name(self):
        out = self.run_guard(tool="amass; rm -rf /")
        self.assertEqual(out.returncode, 2)
        self.assertIn("refused", out.stdout)

    def test_it_says_so_when_the_tool_is_not_installed(self):
        out = self.run_guard(tool="definitely-not-installed")
        self.assertEqual(out.returncode, 127)
        self.assertIn("not installed", out.stdout)


if __name__ == "__main__":
    unittest.main()
