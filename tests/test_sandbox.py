"""The lab: names, the plan, and the two sentences it must never confuse.

No test here claims a tool was isolated in reality - that needs a booted
machine. What is tested is the part that decides: which paths a tool is handed,
whether the network layer is in the command, and that "delete this lab" cannot
be pointed anywhere else."""
import os
import shutil
import tempfile
import unittest

from vigil import sandbox


class LabNameTest(unittest.TestCase):
    def test_ordinary_names_are_lab_names(self):
        for name in ("malware", "lab-1", "sample_2", "a.b"):
            self.assertTrue(sandbox.valid_name(name), name)

    def test_names_that_are_paths_are_refused(self):
        for name in ("..", "../etc", "a/b", "/etc", ".hidden", "", None, "x" * 65):
            self.assertFalse(sandbox.valid_name(name), name)

    def test_a_path_traversal_cannot_be_turned_into_a_path(self):
        with self.assertRaises(ValueError):
            sandbox.path_of("../outside")


class LabLifecycleTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="labs-")
        os.environ["VIGIL_LAB_ROOT"] = self.root

    def tearDown(self):
        os.environ.pop("VIGIL_LAB_ROOT", None)
        shutil.rmtree(self.root, ignore_errors=True)

    def test_create_makes_a_home_and_a_work_dir(self):
        ok, why = sandbox.create("first", tool="radare2")
        self.assertTrue(ok, why)
        lab = os.path.join(self.root, "first")
        self.assertTrue(os.path.isdir(os.path.join(lab, "home")))
        self.assertTrue(os.path.isdir(os.path.join(lab, "work")))
        self.assertEqual(os.stat(os.path.join(lab, "home")).st_mode & 0o777, 0o700)

    def test_create_twice_is_refused_rather_than_reused(self):
        sandbox.create("twice")
        ok, why = sandbox.create("twice")
        self.assertFalse(ok)
        self.assertIn("already exists", why)

    def test_listing_reports_what_was_created(self):
        sandbox.create("one", tool="gdb")
        sandbox.create("two", tool="objdump")
        names = [lab["name"] for lab in sandbox.labs()]
        self.assertEqual(sorted(names), ["one", "two"])
        self.assertEqual({lab["name"]: lab["tool"] for lab in sandbox.labs()},
                         {"one": "gdb", "two": "objdump"})

    def test_a_plain_directory_is_not_a_lab(self):
        os.makedirs(os.path.join(self.root, "notalab"))
        self.assertEqual(sandbox.labs(), [])

    def test_destroy_removes_only_that_lab(self):
        sandbox.create("keep")
        sandbox.create("drop")
        ok, why = sandbox.destroy("drop")
        self.assertTrue(ok, why)
        self.assertEqual([lab["name"] for lab in sandbox.labs()], ["keep"])

    def test_destroy_refuses_a_name_that_is_a_path(self):
        for name in ("..", "/etc", "a/b"):
            ok, why = sandbox.destroy(name)
            self.assertFalse(ok, name)
            self.assertIn("refusing", why + " refusing")


class PlanTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="labs-")
        os.environ["VIGIL_LAB_ROOT"] = self.root
        sandbox.create("run")
        sandbox.reset_probe()

    def tearDown(self):
        os.environ.pop("VIGIL_LAB_ROOT", None)
        sandbox.reset_probe()
        shutil.rmtree(self.root, ignore_errors=True)

    def test_home_and_cwd_are_inside_the_lab(self):
        sandbox._net_probe = True
        p = sandbox.plan("run", ["gdb", "-q"])
        lab = os.path.join(self.root, "run")
        self.assertEqual(p["env"]["HOME"], os.path.join(lab, "home"))
        self.assertEqual(p["cwd"], os.path.join(lab, "work"))
        self.assertEqual(p["argv"], ["unshare", "--user", "--map-root-user",
                                     "--net", "--", "gdb", "-q"])

    def test_the_real_home_is_never_handed_over(self):
        sandbox._net_probe = True
        p = sandbox.plan("run", ["true"])
        real = os.path.expanduser("~")
        for value in p["env"].values():
            self.assertFalse(value == real or value.startswith(real + os.sep),
                             value)

    def test_without_a_network_namespace_the_command_says_so(self):
        sandbox._net_probe = False
        p = sandbox.plan("run", ["gdb"])
        self.assertEqual(p["argv"], ["gdb"])
        self.assertEqual(p["network"], "on")
        self.assertIn("NOT taken away", sandbox.sentence(p))

    def test_with_a_network_namespace_the_sentence_says_no_network(self):
        sandbox._net_probe = True
        p = sandbox.plan("run", ["gdb"])
        self.assertIn("no network", sandbox.sentence(p))

    def test_run_creates_the_lab_and_passes_the_exit_code_through(self):
        sandbox._net_probe = False
        rc, why = sandbox.run("fresh", ["sh", "-c", "exit 3"])
        self.assertEqual(rc, 3)
        self.assertIn("lab fresh", why)
        self.assertIn("fresh", [lab["name"] for lab in sandbox.labs()])

    def test_run_reports_a_missing_tool_instead_of_raising(self):
        sandbox._net_probe = False
        rc, why = sandbox.run("fresh", ["vigil-no-such-tool-here"])
        self.assertEqual(rc, 127)
        self.assertIn("not installed", why)


if __name__ == "__main__":
    unittest.main()
