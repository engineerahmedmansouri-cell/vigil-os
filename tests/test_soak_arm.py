"""The soak must arm from something the session user can actually read.

The soak never printed a line from a booted image, and the reason each time was
the carrier, not the measurement: the first runs had no trigger at all, and the
run on iso-20261222-1509 armed the hog test through SMBIOS while the soak looked
only in fw_cfg - which the live image does not expose, because Debian does not
load qemu_fw_cfg on its own - and said "not armed" in the same boot.

Reading the script cannot tell those apart, so this runs it against a fake SMBIOS
directory and reads what it printed.
"""
import os
import stat
import subprocess
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOAK = os.path.join(ROOT, "configs", "desktop", "usr", "local", "bin", "vigil-soak")


def kill_stale(names):
    """Kill anything left over from an earlier run that would be counted.

    The soak counts command lines, so a decoy from a previous test that is still
    alive is counted again: one test's leftovers made the next test's count 3
    instead of 1. Nothing here belongs to anybody but this test.
    """
    me = os.getpid()
    for entry in os.listdir("/proc"):
        if not entry.isdigit() or int(entry) == me:
            continue
        try:
            with open("/proc/%s/cmdline" % entry, "rb") as fh:
                line = fh.read().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        # only the decoy shape this file starts. A broader match killed the shell
        # that was running the test, whose own command line quoted these names.
        if line.startswith("sh -c sleep") and any(name in line for name in names):
            try:
                os.kill(int(entry), 9)
            except OSError:
                pass
    time.sleep(0.2)


def seen(names):
    """How many of these command-line fragments are on the machine right now."""
    found = 0
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            with open("/proc/%s/cmdline" % entry, "rb") as fh:
                line = fh.read().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if line.startswith("sh -c sleep") and any(n in line for n in names):
            found += 1
    return found


def wait_for(names, want, tries=50):
    for _ in range(tries):
        if seen(names) == want:
            return True
        time.sleep(0.1)
    return False


def run_soak(dmi_files, sample="1", duration=None, decoys=(), decoy_life=30):
    tmp = tempfile.mkdtemp(prefix="soak-")
    dmi = os.path.join(tmp, "dmi")
    os.makedirs(dmi)
    for name, value in dmi_files.items():
        with open(os.path.join(dmi, name), "w") as fh:
            fh.write(value + "\n")
    out = os.path.join(tmp, "console.txt")
    env = dict(os.environ)
    env.update({
        "VIGIL_SOAK_OUT": out,
        "VIGIL_DMI_DIR": dmi,
        "VIGIL_LOG_DIR": os.path.join(tmp, "logs"),
        "VIGIL_SOAK_SAMPLE": sample,
    })
    env.pop("VIGIL_SOAK_SECONDS", None)
    if duration is not None:
        env["VIGIL_SOAK_SECONDS"] = str(duration)
    # stand-ins for the session's own processes, matched the way the soak matches
    # them: on the command line, because the real ones are python scripts whose
    # process name is "python3"
    names = ("vigil-bar", "vigil-dock", "xfdesktop", "vigil.bar", "vigil.dock")
    kill_stale(names)
    wait_for(names, 0)
    running = [subprocess.Popen(["sh", "-c", "sleep %d" % decoy_life, name]) for name in decoys]
    # the soak's first sample must not be a race against the decoys starting
    wait_for(names, len(decoys))
    try:
        subprocess.run([SOAK], env=env, timeout=60, check=False)
    finally:
        for p in running:
            p.kill()
        for p in running:
            p.wait()
        wait_for(names, 0)
    with open(out) as fh:
        return fh.read()


class SoakArming(unittest.TestCase):
    def setUp(self):
        if not os.access(SOAK, os.X_OK):
            os.chmod(SOAK, os.stat(SOAK).st_mode | stat.S_IXUSR)

    def test_arms_from_the_smbios_version_string(self):
        text = run_soak({"product_version": "soak=2", "product_name": "VIGIL-HOGTEST-1"})
        self.assertIn("armed by smbios, duration 2s", text)
        self.assertIn("=== soak start", text)
        self.assertIn("=== soak end verdict=", text)

    def test_arms_from_product_name_when_the_version_is_plain(self):
        text = run_soak({"product_version": "VIGIL", "product_name": "soak=2"})
        self.assertIn("armed by smbios, duration 2s", text)

    def test_says_so_when_nothing_asked_for_it(self):
        text = run_soak({"product_version": "VIGIL", "product_name": "VIGIL-HOGTEST-1"})
        self.assertIn("not armed", text)
        self.assertNotIn("=== soak start", text)

    def test_a_nonsense_duration_is_not_taken_as_one(self):
        text = run_soak({"product_version": "soak=abc", "product_name": "VIGIL-HOGTEST-1"})
        self.assertIn("not armed", text)


class SoakVerdict(unittest.TestCase):
    """A soak on a healthy session has to be able to pass.

    The run on iso-20261222-1844 held 74% of memory free for ten minutes and
    failed anyway, because it counted the bar and the dock by process name and
    those two are python scripts named "python3". These two tests are the pair
    that would have caught it: one with the session's processes present, one
    without.
    """

    def setUp(self):
        if not os.access(SOAK, os.X_OK):
            os.chmod(SOAK, os.stat(SOAK).st_mode | stat.S_IXUSR)
        self.armed = {"product_version": "soak=2", "product_name": "VIGIL-HOGTEST-1"}

    def test_passes_when_the_session_is_still_there(self):
        text = run_soak(self.armed, decoys=("bin/vigil-bar", "bin/vigil-dock", "xfdesktop"))
        self.assertIn("bar=1", text)
        self.assertIn("dock=1", text)
        self.assertIn("xfdesktop=1", text)
        self.assertIn("verdict=PASS", text)

    def test_counts_the_module_shape_as_well_as_the_script_path(self):
        # the image may start the bar as /usr/bin/vigil-bar or as
        # python3 -m vigil.bar; the count has to see both
        text = run_soak(self.armed, decoys=("vigil.bar", "vigil.dock", "xfdesktop"))
        self.assertIn("bar=1", text)
        self.assertIn("dock=1", text)
        self.assertIn("verdict=PASS", text)

    def test_a_session_that_is_young_is_not_a_failure(self):
        # the soak starts with the session: at t=0 the bar does not exist yet, and
        # the run on iso-20261223-0514 failed for exactly that reason while every
        # one of its last twenty samples had bar=1 dock=1 xfdesktop=1
        text = run_soak(self.armed, decoys=("vigil-bar", "vigil-dock", "xfdesktop"),
                        decoy_life=30)
        self.assertIn("verdict=PASS", text)
        self.assertNotIn("lost a process", text)

    def test_fails_when_a_process_it_had_disappears(self):
        # present at the start, gone two seconds later: that is a lost process
        text = run_soak({"product_version": "soak=4", "product_name": "VIGIL-HOGTEST-1"},
                        decoys=("vigil-bar", "vigil-dock", "xfdesktop"), decoy_life=2)
        self.assertIn("bar=1", text)
        self.assertIn("bar=0", text)
        self.assertIn("verdict=FAIL", text)
        self.assertIn("lost a process", text)


if __name__ == "__main__":
    unittest.main()
