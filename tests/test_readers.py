"""Every place the tree reads a text file as a list, fed a deliberately awkward
line.

Three defects today were the same shape: a sudo group with no sudo package, sudo
missing from the list, and seven packages on one line read as one. Each was
found by reading a file rather than running it, and none was caught by a test,
because the tests asserted the shape of a list rather than what the reader did
with the awkward lines a real list contains.

So these tests feed the awkward line on purpose: several items on one line, a
comment at the end, a version column, trailing whitespace, a blank line, a
duplicate, and a line that is only a comment.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from vigil import installplan, launchcheck  # noqa: E402

DEB_NAME = re.compile(r"^[a-z0-9][a-z0-9.+-]*(:[a-z0-9-]+)?$")


class PackageListReader(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.dir, "configs", "desktop"))
        self.path = os.path.join(self.dir, "configs", "desktop",
                                 "packages-desktop.txt")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, text):
        with open(self.path, "w") as fh:
            fh.write(text)
        return installplan.read_packages(self.dir)

    def test_several_items_on_one_line(self):
        names = self.write("a-pkg, b-pkg, c-pkg\n")
        self.assertEqual(["a-pkg", "b-pkg", "c-pkg"], names)

    def test_version_column_and_trailing_comment(self):
        names = self.write("sudo  1.9.16p2-3+deb13u5  # how the account becomes root\n")
        self.assertEqual(["sudo"], names)

    def test_blank_lines_comment_only_lines_and_trailing_space(self):
        names = self.write("\n# only a comment\n   \npkg-one   \n\n")
        self.assertEqual(["pkg-one"], names)

    def test_a_duplicate_is_listed_once(self):
        names = self.write("dup\nother\ndup\n")
        self.assertEqual(["dup", "other"], names)

    def test_awkward_separators_never_survive_into_a_name(self):
        names = self.write("one, two ,  three\nfour\tfive\n")
        for name in names:
            self.assertNotIn(",", name)
            self.assertNotIn(" ", name)
            self.assertNotIn("\t", name)


class TheRealListsParseIntoRealNames(unittest.TestCase):
    """The class-level guard: whatever the lists hold, what comes out of the
    reader has to be package names. A comma that survives is the defect."""

    def test_the_installer_list(self):
        names = installplan.read_packages(ROOT)
        self.assertGreater(len(names), 0)
        for name in names:
            self.assertRegex(name, DEB_NAME, "%r is not a package name" % name)

    def test_the_iso_list(self):
        path = os.path.join(ROOT, "build", "iso", "minimal", "packages-minimal.txt")
        names = []
        with open(path) as fh:
            for line in fh:
                line = line.split("#", 1)[0].strip()
                if not line:
                    continue
                for field in line.split(","):
                    if field.split():
                        names.append(field.split()[0])
        self.assertGreater(len(names), 20)
        for name in names:
            self.assertRegex(name, DEB_NAME, "%r is not a package name" % name)


class LaunchRecordReader(unittest.TestCase):
    """launch-check.jsonl is one JSON object per line. A blank line, a line cut
    off by a full disk, or a duplicate must not make the reader lose the lines
    around it."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "launch-check.jsonl")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_blank_junk_and_duplicate_lines(self):
        with open(self.path, "w") as fh:
            fh.write(json.dumps({"command": "dig", "state": "ok"}) + "\n")
            fh.write("\n")
            fh.write("{not json\n")
            fh.write(json.dumps({"command": "nmap", "state": "ok"}) + "\n")
            fh.write(json.dumps({"command": "dig", "state": "failed"}) + "\n")
        rec = launchcheck.load(self.path)
        self.assertEqual({"dig", "nmap"}, set(rec))
        self.assertEqual("failed", rec["dig"]["state"])

    def test_no_record_is_not_an_empty_record(self):
        self.assertIsNone(launchcheck.load(os.path.join(self.dir, "absent.jsonl")))


if __name__ == "__main__":
    unittest.main()
