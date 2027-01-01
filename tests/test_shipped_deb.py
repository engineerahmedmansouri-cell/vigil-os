"""The package the installer puts on the machine carries every program.

Found on 1 January, from the installed system's own lightdm log on a disk the
installer had just written:

    [+1.28s] DEBUG: Session pid=1141: Running command vigil-greeter
    [+1.46s] DEBUG: Session pid=1141: Exited with return value 1
    [+1.47s] DEBUG: Seat seat0: Stopping; failed to start a greeter

The disk had `greeter-session=vigil-greeter`, the xgreeters entry, and no
/usr/bin/vigil-greeter: the .deb in the repository had been built before
build-packages.sh learned to install the six entry points, and nothing rebuilt
it. The live image hid it - autologin wins, so the greeter never runs there -
and the install test hid it - that harness builds fresh packages first. On a
machine installed from the medium, lightdm started X, failed to start a greeter,
stopped, and systemd started it again, about 700 times in half an hour, and the
machine never reached a login screen.

So this reads the .deb the image actually carries and asserts that every program
in src/bin is inside it. A list is not a package.
"""
import os
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEB = os.path.join(ROOT, "build", "out", "repo", "pool", "main", "v",
                   "vigil-toolctl_0.1_all.deb")


# src/bin holds one program that is not a desktop entry point: the tool
# installer's own check, which build-iso.sh puts at /opt/vigil/iso for the
# catalogue step. The image runs it from there, so the package does not carry it.
NOT_A_DESKTOP_PROGRAM = {"vigil-hexstrike-check"}


def shipped_programs():
    """Every desktop program in src/bin, which is what the machine runs."""
    here = os.path.join(ROOT, "src", "bin")
    return sorted(n for n in os.listdir(here)
                  if os.path.isfile(os.path.join(here, n))
                  and n not in NOT_A_DESKTOP_PROGRAM)


def deb_contents(deb):
    out = subprocess.run(["dpkg-deb", "-c", deb], capture_output=True, text=True)
    if out.returncode != 0:
        raise AssertionError("could not read %s: %s" % (deb, out.stderr.strip()))
    names = []
    for line in out.stdout.splitlines():
        parts = line.split(None, 5)
        if len(parts) == 6:
            names.append(parts[5].lstrip("./"))
    return names


class PackageCarriesEveryProgram(unittest.TestCase):
    def setUp(self):
        self.assertTrue(os.path.isfile(DEB), "the repository carries no vigil-toolctl: %s" % DEB)
        self.contents = deb_contents(DEB)

    def test_the_deb_is_readable(self):
        self.assertIn("usr/bin/vigil", self.contents)

    def test_every_program_in_src_bin_is_installed(self):
        missing = [n for n in shipped_programs() if "usr/bin/" + n not in self.contents]
        self.assertEqual(missing, [],
                         "src/bin has programs the package does not install: %s. "
                         "The image runs them from the tree; an installed machine "
                         "only has what the .deb carries. Run build/build-packages.sh "
                         "and build/sign-repo.sh and commit the result." % ", ".join(missing))

    def test_the_greeter_the_gate_names_is_one_of_them(self):
        # the two files the installer copies onto the machine name this program,
        # and lightdm runs it as the login screen
        conf = os.path.join(ROOT, "configs", "desktop", "etc", "lightdm",
                            "lightdm.conf.d", "60-vigil-greeter.conf")
        if not os.path.isfile(conf):
            self.skipTest("no greeter configuration in the tree")
        with open(conf, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("greeter-session=vigil-greeter", text)
        self.assertIn("usr/bin/vigil-greeter", self.contents)


if __name__ == "__main__":
    unittest.main()
