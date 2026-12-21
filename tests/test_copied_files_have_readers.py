"""Every file the installer copies needs a program that reads it.

Found on 16 Dec, by asking the question rather than checking a list: the
installer copied `etc/lightdm/lightdm.conf.d/60-vigil-greeter.conf` and
`usr/share/xgreeters/vigil-greeter.desktop` onto the installed machine, and
`packages-desktop.txt` did not name lightdm. On the installed system nothing
would have read those files: the machine would have booted to a text console
with no login screen. A file being present is not a file being read.

So this walks `configs/desktop/` - the tree the installer copies - and for every
file names the package that reads it, then asserts that package is in the list
the installer installs. Where the reader ships in the base system, it is named
as base rather than required, and that is a statement about Debian's priority,
not an exemption from thinking.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from vigil import installplan  # noqa: E402

ACCOUNT = {"user": "vigil", "password": "throwaway-for-the-plan-only"}

TREE = os.path.join(ROOT, "configs", "desktop")

# VIGIL's own three packages are not in Debian. They travel as signed .debs on
# the medium and the plan installs them with dpkg -i, so they are satisfied by
# that step rather than by packages-desktop.txt.
FROM_THE_MEDIUM = {"vigil-toolctl", "vigil-panel", "vigil-brand"}

# path prefix -> (reader package, is_base)
# is_base means the reader is part of a Debian base install, so it is not
# expected on the package list. Anything not base must be on the list.
RULES = [
    ("etc/lightdm/lightdm.conf.d/", "lightdm", False),
    ("etc/lightdm/lightdm-gtk-greeter.conf", "lightdm-gtk-greeter", False),
    ("usr/share/xgreeters/", "lightdm", False),
    ("usr/share/xsessions/", "lightdm", False),
    ("usr/share/backgrounds/", "xfdesktop4", False),
    ("xdg/xfce4/xfce4-terminal/", "xfce4-terminal", False),
    ("xdg/xfce4/xfconf/xfce-perchannel-xml/", "xfconf", False),
    ("xdg/xfce4/helpers.rc", "xfce4-session", False),
    ("xdg/mimeapps.list", "xdg-utils", True),
    ("etc/firefox-esr/", "firefox-esr", False),
    ("etc/nftables.conf", "nftables", False),
    ("etc/apt/", "apt", True),
    ("etc/systemd/", "systemd", True),
    ("etc/profile.d/", "bash", True),
    ("etc/xdg/", "xdg-utils", True),
    ("usr/share/applications/", "desktop-file-utils", True),
    ("usr/share/themes/", "gtk+3.0", True),
    ("usr/share/fonts/", "fontconfig", True),
    ("usr/share/icons/", "gtk+3.0", True),
    ("usr/share/vigil/", "vigil-toolctl", False),
    ("etc/vigil/", "vigil-toolctl", False),
    ("usr/share/applications/", "desktop-file-utils", True),
    ("usr/local/bin/", "bash", True),
    # the gate's log directory: systemd-tmpfiles makes it at boot, before
    # lightdm runs, which is the only way a greeter running as the lightdm user
    # gets a writable directory under /var/log
    ("usr/lib/tmpfiles.d/", "systemd", True),
    ("etc/live/", "live-config", True),
    ("etc/skel/", "bash", True),
    ("etc/environment", "pam", True),
    ("etc/sudoers.d/", "sudo", False),
    ("etc/modules-load.d/", "systemd", True),
    ("etc/sysctl.d/", "systemd", True),
    ("etc/xfce4/", "xfce4-session", False),
    ("etc/security/", "pam", True),
    ("etc/polkit-1/", "polkitd", True),
    ("etc/dconf/", "dconf-gsettings-backend", True),
    ("etc/gtk-3.0/", "gtk+3.0", True),
    # the package list itself is read by the installer on the live medium, not
    # by anything on the installed machine
    ("packages-desktop.txt", "installer", True),
    # and so is the list of jobs the installed machine has to be able to do:
    # build/iso/check-installed-packages.py reads it during the install, and it
    # is what turns "the list looks complete" into a machine that can draw a
    # login screen
    ("packages-required.txt", "installer", True),
    # the catalogue's tools as packages: read by build/iso/install-tools.py in the
    # build and by the same script on the installed target
    ("packages-tools.txt", "installer", True),
]


def reader_for(rel):
    """The rule that applies to a path, longest prefix first."""
    best = None
    for prefix, reader, base in RULES:
        if rel == prefix or rel.startswith(prefix):
            if best is None or len(prefix) > len(best[0]):
                best = (prefix, reader, base)
    return best


class EveryCopiedFileHasAReader(unittest.TestCase):
    def setUp(self):
        self.packages = set(installplan.read_packages(ROOT))

    def test_every_file_matches_a_rule(self):
        unmatched = []
        for dirpath, _dirs, files in os.walk(TREE):
            for name in files:
                rel = os.path.relpath(os.path.join(dirpath, name), TREE)
                if reader_for(rel) is None:
                    unmatched.append(rel)
        self.assertEqual([], sorted(unmatched),
                         "these files are copied to the installed system and no "
                         "rule names the program that reads them")

    def test_every_reader_is_installed(self):
        missing = {}
        for dirpath, _dirs, files in os.walk(TREE):
            for name in files:
                rel = os.path.relpath(os.path.join(dirpath, name), TREE)
                rule = reader_for(rel)
                if rule is None:
                    continue
                _prefix, reader, base = rule
                if base or reader in self.packages or reader in FROM_THE_MEDIUM:
                    continue
                missing.setdefault(reader, []).append(rel)
        report = "\n".join("%s is read by %s, which is not in packages-desktop.txt: %s"
                           % (len(paths), reader, ", ".join(sorted(paths)[:3]))
                           for reader, paths in sorted(missing.items()))
        self.assertEqual("", report,
                         "the installer would copy files onto the machine with "
                         "nothing there to read them")

    def test_the_plan_installs_our_own_packages(self):
        """The step that makes the mapping above true for our own files."""
        steps = installplan.main_plan("/dev/null", tree_root=ROOT, account=ACCOUNT,
                                      deb_dir=os.path.join(ROOT, "build", "out",
                                                           "repo", "pool", "main", "v"))
        titles = [s["title"] for s in steps]
        self.assertIn("Put VIGIL's own packages on it", titles)
        step = steps[titles.index("Put VIGIL's own packages on it")]
        joined = " ".join(" ".join(c) if isinstance(c, list) else str(c)
                          for c in step["cmds"])
        self.assertIn("dpkg -i", joined)
        self.assertIn("vigil-toolctl", joined)

    def test_the_gate_specifically(self):
        """The one that would have shipped as a black screen."""
        self.assertIn("lightdm", self.packages)
        self.assertTrue(os.path.exists(os.path.join(
            TREE, "etc", "lightdm", "lightdm.conf.d", "60-vigil-greeter.conf")))
        self.assertTrue(os.path.exists(os.path.join(
            TREE, "usr", "share", "xgreeters", "vigil-greeter.desktop")))


if __name__ == "__main__":
    unittest.main()
