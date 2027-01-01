"""The installer's plan refuses before it writes.

The first run of the installer proof found the opposite: on a 600 MB disk the
installer partitioned it, made two filesystems, and only stopped at debootstrap.
The disk was gone by the time anything asked whether it was big enough.
"""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from vigil import installplan  # noqa: E402


# the account the plan now requires before it will build a main or vm plan
ACCOUNT = {"user": "vigil", "password": "throwaway-for-the-plan-only"}
# the built packages; the plan refuses without them, because an installed machine
# with our configuration and nothing that reads it is not a VIGIL
DEBS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "build", "out", "repo", "pool", "main", "v")


def image(dirname, name, gb):
    path = os.path.join(dirname, name)
    with open(path, "wb") as fh:
        fh.truncate(int(gb * 1000 ** 3))
    return path


class MainPathRefusesBeforeWriting(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        # the images are sparse, but their length still counts against disk:
        # 20 GB each, so they go as soon as the case is done
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_a_disk_too_small_is_refused_and_names_both_numbers(self):
        path = image(self.dir, "small.img", 0.6)
        result = installplan.plan("main", path, account=ACCOUNT)
        self.assertFalse(result["ok"])
        self.assertIn("600 MB", result["why"])
        self.assertIn("12 GB", result["why"])
        self.assertIn("nothing has been written", result["why"])

    def test_a_big_enough_disk_is_planned(self):
        path = image(self.dir, "big.img", 20)
        result = installplan.plan("main", path, tools=lambda t: "/usr/bin/" + t,
                                  net=lambda: True, account=ACCOUNT, deb_dir=DEBS)
        self.assertTrue(result["ok"])
        # partition, filesystems, base, fstab, account, tree, the chroot's
        # kernel filesystems, packages, the tools Debian does not package, our
        # packages, the check that the machine can do what the live image does,
        # identity, the panel's firewall snapshot, bootloader
        self.assertEqual(15, len(result["steps"]))
        titles = [st["title"] for st in result["steps"]]
        self.assertIn("Put VIGIL's own packages on it", titles)
        self.assertIn("Put the tools Debian does not package on it", titles)
        self.assertIn("Check the machine can do what the live image does", titles)
        self.assertIn("Write the file system table", titles)

    def test_the_package_steps_cannot_stop_at_a_conffile_prompt(self):
        # install test 11 stopped with "end of file at conffile prompt" and exit
        # 100, after the tree's own /etc/lightdm files were copied in and the
        # package that owns them was installed on top. Both package steps have
        # to answer that prompt in advance, and keep our file.
        path = image(self.dir, "big.img", 20)
        result = installplan.plan("main", path, tools=lambda t: "/usr/bin/" + t,
                                  net=lambda: True, account=ACCOUNT, deb_dir=DEBS)
        self.assertTrue(result["ok"])
        cmds = [c for st in result["steps"] for c in st["cmds"]]
        apt = [c for c in cmds if "apt-get" in c and "install" in c]
        self.assertTrue(apt, "no apt-get install in the plan")
        self.assertIn("-o", apt[0])
        self.assertIn("Dpkg::Options::=--force-confold", apt[0])
        dpkg = [c for c in cmds if "dpkg" in c]
        self.assertTrue(dpkg, "no dpkg -i in the plan")
        self.assertIn("--force-confold", dpkg[0])

    def test_a_missing_tool_refuses_before_the_disk_is_touched(self):
        path = image(self.dir, "big.img", 20)
        result = installplan.plan(
            "main", path, account=ACCOUNT, deb_dir=DEBS,
            tools=lambda t: None if t == "debootstrap" else "/usr/bin/" + t,
            net=lambda: True)
        self.assertFalse(result["ok"])
        self.assertIn("debootstrap", result["why"])
        self.assertIn("nothing has been written", result["why"])

    def test_an_unreachable_archive_refuses_before_the_disk_is_touched(self):
        path = image(self.dir, "big.img", 20)
        result = installplan.plan("main", path, tools=lambda t: "/usr/bin/" + t,
                                  net=lambda: False, account=ACCOUNT)
        self.assertFalse(result["ok"])
        self.assertIn("cannot be reached", result["why"])

    def test_a_size_that_cannot_be_read_is_not_guessed_at(self):
        result = installplan.plan("main", os.path.join(self.dir, "missing.img"), account=ACCOUNT)
        self.assertFalse(result["ok"])
        self.assertIn("could not be read", result["why"])

    def test_a_mounted_partition_refuses_the_whole_disk(self):
        # /proc/mounts is read, not mocked: the case uses whatever is mounted
        # on the machine running the tests, if anything is.
        try:
            with open("/proc/mounts") as fh:
                sources = [line.split()[0] for line in fh if line.startswith("/dev/")]
        except OSError:
            self.skipTest("no /proc/mounts")
        if not sources:
            self.skipTest("nothing from /dev is mounted here")
        disk = "/dev/" + installplan._parent_disk(os.path.basename(sources[0]))
        why = installplan.target_in_use(disk)
        self.assertIn("is in use", why)
        self.assertIn("Nothing is written", why)


if __name__ == "__main__":
    unittest.main()


class PackageListIsReadWhole(unittest.TestCase):
    """The list carries one line with seven packages separated by commas. A
    reader that took the first word installed a desktop with no window manager
    and no session, and said the plan was fine."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, "configs", "desktop"))
        self.path = os.path.join(self.dir, "configs", "desktop",
                                 "packages-desktop.txt")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_a_comma_separated_line_yields_every_name(self):
        with open(self.path, "w") as fh:
            fh.write("# comment\n"
                     "sudo  1.9.16p2-3+deb13u5  # how the account becomes root\n"
                     "xfce4-panel, xfce4-session, xfce4-terminal, thunar, "
                     "xfdesktop4, xfwm4, firefox-esr\n")
        names = installplan.read_packages(self.dir)
        for want in ("sudo", "xfce4-panel", "xfce4-session", "xfce4-terminal",
                     "thunar", "xfdesktop4", "xfwm4", "firefox-esr"):
            self.assertIn(want, names)

    def test_the_real_list_names_the_session_and_the_window_manager(self):
        real = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        names = installplan.read_packages(real)
        self.assertIn("xfwm4", names)
        self.assertIn("xfce4-session", names)
        self.assertIn("sudo", names)


class TheBootloaderMatchesTheFirmware(unittest.TestCase):
    """A disk the machine cannot start is not an install.

    docs/HARDWARE.md said for weeks that the stick boots on BIOS and on UEFI and
    that the installed disk boots on UEFI only, because the installer ran
    `grub-install --target=x86_64-efi` and nothing else. That was true and it was
    a hole: a machine with legacy firmware could start the stick, run the whole
    install, watch it report success, and then not boot what it wrote. The plan
    now takes the firmware and writes the bootloader for it.
    """

    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def commands(self, efi):
        path = image(self.dir, "big.img", 20)
        result = installplan.plan("main", path, tools=lambda t: "/usr/bin/" + t,
                                  net=lambda: True, account=ACCOUNT, deb_dir=DEBS,
                                  efi=efi)
        self.assertTrue(result["ok"], result.get("why"))
        return [c for st in result["steps"] for c in (st.get("cmds") or [])]

    @staticmethod
    def flatten(cmds):
        """Every command as one string, so a case can look for an argument."""
        out = []
        for c in cmds:
            if isinstance(c, list):
                out.append(" ".join(str(x) for x in c))
        return out

    def test_the_panel_can_read_the_firewall_on_an_installed_machine(self):
        # The unit is copied onto the machine either way. Only an enabled unit
        # writes /run/vigil/firewall.ruleset, and without that file the panel's
        # firewall check answers UNKNOWN for the life of the machine.
        flat = self.flatten(self.commands(True))
        self.assertTrue(any("systemctl enable vigil-firewall-snapshot.service" in c
                            for c in flat), flat)

    def test_a_uefi_machine_gets_the_efi_bootloader(self):
        flat = self.flatten(self.commands(True))
        self.assertTrue(any("grub-install --target=x86_64-efi" in c for c in flat), flat)
        self.assertFalse(any("--target=i386-pc" in c for c in flat))
        self.assertTrue(any(c.startswith("mkfs.vfat") for c in flat))

    def test_a_bios_machine_gets_the_bios_bootloader(self):
        flat = self.flatten(self.commands(False))
        self.assertTrue(any("grub-install --target=i386-pc" in c for c in flat), flat)
        self.assertFalse(any("--target=x86_64-efi" in c for c in flat))

    def test_a_bios_machine_gets_a_partition_to_put_the_second_stage_in(self):
        # core.img does not fit in the MBR's 440 bytes, so a GPT disk booted by
        # BIOS needs a BIOS boot partition; sgdisk's type for it is ef02
        flat = self.flatten(self.commands(False))
        self.assertTrue(any("ef02" in c for c in flat), flat)
        # and no FAT on it: it is raw space GRUB writes into
        self.assertFalse(any(c.startswith("mkfs.vfat") for c in flat))

    def test_a_bios_machine_gets_no_efi_partition_in_its_fstab(self):
        flat = self.flatten(self.commands(False))
        fstab = [c for c in flat if "write-fstab.py" in c]
        self.assertEqual(1, len(fstab))
        self.assertNotIn("--efi-part", fstab[0])
        uefi_fstab = [c for c in self.flatten(self.commands(True))
                      if "write-fstab.py" in c]
        self.assertIn("--efi-part", uefi_fstab[0])
