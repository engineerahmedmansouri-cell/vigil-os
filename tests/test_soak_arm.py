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
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOAK = os.path.join(ROOT, "configs", "desktop", "usr", "local", "bin", "vigil-soak")


def run_soak(dmi_files, sample="1"):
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
    subprocess.run([SOAK], env=env, timeout=60, check=False)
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


if __name__ == "__main__":
    unittest.main()
