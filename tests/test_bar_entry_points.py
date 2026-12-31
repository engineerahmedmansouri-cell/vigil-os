"""The image has to ship a bar and a dock of its own.

For five builds the live image had neither. The only place vigil-bar and
vigil-dock were installed from was the vigil-toolctl package in build/out, which
was built before either of them existed, so the session's find_bin never found
them and the screen showed the stock xfce4-panel wearing VIGIL's layout instead.
Three soak verdicts called the session lost and were right; a screenshot looked
like a desktop and was not.

This test reads the image build for the two entry points and the files behind
them, so the next build cannot quietly go back to a bar that is a picture of a
bar.
"""
import os
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build", "iso", "build-iso.sh")
BIN = os.path.join(ROOT, "src", "bin")


PANEL_XML = os.path.join(ROOT, "configs", "desktop", "xdg", "xfce4", "xfconf",
                         "xfce-perchannel-xml", "xfce4-panel.xml")


class TheStockPanelDoesNotDrawOverOurBar(unittest.TestCase):
    """Two bars and two docks were on screen in every boot test until now."""

    def setUp(self):
        self.tree = ET.parse(PANEL_XML).getroot()

    def test_the_shipped_layout_defines_exactly_one_panel(self):
        # two panels were the second dock; none at all made xfce4-panel invent a
        # default one that covered our bar with a strip of background
        panels = self.tree.find("./property[@name='panels']")
        self.assertIsNotNone(panels)
        self.assertEqual([v.get("value") for v in panels.findall("value")], ["1"])

    def test_if_a_panel_is_ever_restored_it_shows_all_four_readouts(self):
        # cpu and mem were on, swap and net were off: the two the machine's state
        # actually depends on at 2 GB were the two that were not shown
        props = {p.get("name"): p.get("value")
                 for p in self.tree.iter("property")}
        for key in ("cpu", "mem", "swap", "net"):
            self.assertEqual(props.get(key), "true", "systemload %s is off" % key)


class BarAndDockShip(unittest.TestCase):
    def setUp(self):
        with open(BUILD, encoding="utf-8") as fh:
            self.build = fh.read()

    def test_the_image_installs_both_entry_points_from_the_tree(self):
        for name in ("vigil-bar", "vigil-dock"):
            self.assertIn(name, self.build, "%s is not installed by the image build" % name)
            self.assertTrue(os.path.isfile(os.path.join(BIN, name)),
                            "src/bin/%s does not exist" % name)

    def test_the_install_loop_is_the_one_that_runs(self):
        # the loop copies from $KIT/src/bin into /usr/local/bin, which is the
        # first directory the session's find_bin looks in
        # the loop copies the bar and the dock (and the installer, which the
        # stick needs); the assertion is that both are in it, not that the list
        # has stayed exactly two long
        self.assertIn('for b in vigil-bar vigil-dock', self.build)
        self.assertIn('install -m 0755 "/opt/vigil/py/$b" "/usr/local/bin/$b"', self.build)

    def test_the_session_clears_the_stock_panel_after_xfconfd_is_up(self):
        # on iso-20261223-0714 the stock panel and our bar were both on screen:
        # the empty ran before xfce4-session existed, so xfconf-query had no daemon
        # to talk to. The session waits for xfconfd now.
        with open(os.path.join(ROOT, "configs", "desktop", "usr", "local", "bin",
                               "vigil-session"), encoding="utf-8") as fh:
            session = fh.read()
        self.assertIn("pgrep -x xfconfd", session)
        self.assertIn("xfconf-query -c xfce4-panel -p /panels -r -R", session)
        # and not killed: killing it provoked a restart loop (install test 60)
        self.assertNotIn("pkill -x xfce4-panel", session)
        # the wait has to come before the empty, or the empty is what it was
        self.assertLess(session.index("pgrep -x xfconfd"),
                        session.index("xfconf-query -c xfce4-panel -p /panels -r -R"))

    def test_the_session_it_starts_does_not_include_the_panel(self):
        # removing the autostart entry did nothing: the panel is in the session's
        # own client list. The shipped session definition leaves it out.
        path = os.path.join(ROOT, "configs", "desktop", "xdg", "xfce4", "xfconf",
                            "xfce-perchannel-xml", "xfce4-session.xml")
        text = open(path, encoding="utf-8").read()
        self.assertNotIn("xfce4-panel", text.split("-->", 1)[-1],
                         "the shipped session starts the stock panel")
        for client in ("xfwm4", "xfdesktop", "xfsettingsd"):
            self.assertIn(client, text)

    def test_the_stock_panel_cannot_autostart(self):
        # it was still running on iso-20261223-1139 and drew an empty strip across
        # the top of our bar: the user-level Hidden override was not enough
        self.assertIn("rm -f /etc/xdg/autostart/xfce4-panel.desktop", self.build)

    def test_the_session_looks_where_they_are_installed(self):
        with open(os.path.join(ROOT, "configs", "desktop", "usr", "local", "bin",
                               "vigil-session"), encoding="utf-8") as fh:
            session = fh.read()
        self.assertIn("for prog in vigil-bar vigil-dock; do", session)
        self.assertIn("/usr/local/bin", session)


if __name__ == "__main__":
    unittest.main()


class TheBarProvesItIsOnTheScreen(unittest.TestCase):
    """iso-20261223-2009 ran vigil-bar and drew nothing along the top.

    Every count in that boot said the bar was there, because every count asked
    the process table. A process is not a window, and a photograph of a black
    strip is not a bar. These pin the three things that make the difference
    visible: the window is moved after it exists, it reports its own geometry,
    and the boot test fails when the top of the screen is one flat colour.
    """

    def setUp(self):
        with open(os.path.join(ROOT, "src", "vigil", "bar.py"), encoding="utf-8") as fh:
            self.bar = fh.read()

    def test_the_window_is_moved_after_it_is_shown(self):
        # a dock-type window moved before it exists is a request to a window
        # manager, and that boot had none: the dock moves after show and has
        # always been on screen, the bar moved before and never was
        self.assertLess(self.bar.index("bar.show_all()"),
                        self.bar.index("bar.move(0, 0)"),
                        "the bar is moved before it is shown")

    def test_the_bar_writes_what_its_own_window_is_doing(self):
        self.assertIn("bar-state.txt", self.bar)
        self.assertIn("is_viewable()", self.bar)
        self.assertIn("map-event", self.bar)

    def test_the_entry_point_opens_the_display_before_it_measures_it(self):
        # without this the screen is None and the bar is built 1920 wide on a
        # 1280 screen
        with open(os.path.join(BIN, "vigil-bar"), encoding="utf-8") as fh:
            entry = fh.read()
        self.assertIn("Gtk.init_check", entry)
        self.assertLess(entry.index("Gtk.init_check"), entry.index("get_width"))


class TheBootTestFailsOnABarThatIsNotDrawn(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "build", "iso", "bar-verdict.sh"), encoding="utf-8") as fh:
            self.gate = fh.read()
        with open(os.path.join(ROOT, ".github", "workflows", "boot-test.yml"), encoding="utf-8") as fh:
            self.workflow = fh.read()

    def test_the_gate_judges_the_pixels_and_the_window(self):
        self.assertIn("distinct colours", self.gate)
        self.assertIn("*mapped=1*", self.gate)
        self.assertIn("exit 1", self.gate)

    def test_the_gate_reads_the_last_line_of_the_timeline(self):
        # bar-state.txt is a timeline whose first line is written before the
        # window exists, so it always says mapped=0. iso-20261226-1806 had the
        # bar on the screen and this gate failed it for reading line one.
        self.assertIn("grep 'mapped=' | tail -1", self.gate)

    def test_the_gate_also_requires_a_desktop_under_the_bar(self):
        # a bar over a black screen with a session-manager error dialog is what
        # iso-20261226-1806 photographed
        self.assertIn("--- xfdesktop:", self.gate)
        self.assertIn("no desktop process (xfdesktop) is running", self.gate)

    def test_the_boot_test_runs_the_gate(self):
        self.assertIn("bar-verdict.sh", self.workflow)
