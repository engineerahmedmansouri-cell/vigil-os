"""What the session and the guard promise, pinned so a tidy-up cannot undo it.

Three of these were written from a failing boot or install test, and each one is
the kind of line that looks like a detail until it is gone:

  * the gate asks LightDM for the VIGIL session by name, and the drop-in names it
    too - install test 57 authenticated correctly and opened Debian's XFCE;
  * the stock panel is emptied for the user rather than killed, because the
    session manager restarts a panel that is killed (install test 60 killed it
    nine times in thirty seconds);
  * the wallpaper is read back after it is set, because every property said VIGIL
    while the screen showed Debian's teal (install test 59);
  * the scope's probe ignores SIGTERM, because systemd-oomd signals every process
    in the unit and the wrapper died before it could record what the kernel saw
    (boot test 36);
  * and the guard only says the scope "did not start" when the scope left no
    probe behind, because systemd-run writes to stderr when the process it
    watches is killed (boot test 37).
"""
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BIN = os.path.join(ROOT, "configs", "desktop", "usr", "local", "bin")
DROP_IN = os.path.join(ROOT, "configs", "desktop", "etc", "lightdm",
                       "lightdm.conf.d", "60-vigil-greeter.conf")


def read(path):
    with open(path) as fh:
        return fh.read()


class TheSessionStartsOurSurfaces(unittest.TestCase):
    def setUp(self):
        self.session = read(os.path.join(BIN, "vigil-session"))

    def test_the_stock_panel_layout_is_emptied_for_the_user(self):
        self.assertIn("xfconf-query -c xfce4-panel -p /panels -r -R", self.session)

    def test_the_panel_is_not_killed(self):
        # killing it provoked a restart loop; emptying its layout does not
        self.assertNotIn("pkill -x xfce4-panel", self.session)

    def test_the_bar_and_the_dock_are_started_from_here(self):
        # the stock panel is not started any more (see xfce4-session.xml), so
        # these two are the only surfaces at the top and the left edge
        self.assertIn("for prog in vigil-bar vigil-dock; do", self.session)
        self.assertIn('echo "started: $path"', self.session)

    def test_etc_xdg_is_always_in_the_config_dirs(self):
        # iso-20261223-2009 put "Unable to load a failsafe session ... must
        # include /etc" in the middle of the screen and started no session:
        # setting XDG_CONFIG_DIRS only when it was empty was not enough, because
        # lightdm passed a value without /etc in it.
        self.assertIn("/etc/xdg", self.session)
        self.assertIn('*:/etc/xdg:*)', self.session,
                      "the session does not check that /etc/xdg is in XDG_CONFIG_DIRS")
        self.assertNotIn(': "${XDG_CONFIG_DIRS:=/etc/xdg}"', self.session,
                         "an empty-only default is what failed on iso-20261223-2009")

    def test_the_session_starts_the_desktop_itself(self):
        # iso-20261226-1806 put "Session Manager Error / Unable to load a
        # failsafe session" in the middle of the screen, with our bar drawing
        # above it and no desktop behind it: xfce4-session could not read the
        # session definition and started nothing. The three programs that are
        # the desktop are started here now.
        self.assertIn("for prog in xfwm4 xfsettingsd xfdesktop; do", self.session)
        self.assertIn('wait "$WM_PID"', self.session)

    def test_it_does_not_hand_the_session_to_xfce4_session(self):
        self.assertNotIn("exec xfce4-session", self.session,
                         "the session manager is what failed; it is not started")

    def test_a_session_with_no_window_manager_says_so(self):
        self.assertIn("no window manager could be started", self.session)

    def test_the_bar_state_goes_to_the_serial_console(self):
        # the boot test can only grep the serial log; a screenshot of the top
        # strip proved nothing while the strip was black
        self.assertIn("=== bar state", self.session)
        self.assertIn("bar-state.txt", self.session)



class TheWallpaperIsCheckedNotAssumed(unittest.TestCase):
    def setUp(self):
        self.wallpaper = read(os.path.join(BIN, "vigil-wallpaper"))

    def test_it_reads_back_what_the_desktop_will_draw(self):
        self.assertIn("read back", self.wallpaper)
        self.assertIn("last-image", self.wallpaper)


class TheGateNamesItsSession(unittest.TestCase):
    def test_the_drop_in_names_the_session(self):
        self.assertIn("user-session=vigil", read(DROP_IN))

    def test_the_greeter_names_the_session_too(self):
        greeter = read(os.path.join(ROOT, "src", "vigil", "greeter.py"))
        self.assertIn("def _session_key", greeter)
        self.assertIn("asking lightdm to start session", greeter)


class TheGuardCanSeeWhatTheKernelDid(unittest.TestCase):
    def setUp(self):
        self.guard = read(os.path.join(BIN, "vigil-guard"))

    def test_the_scope_probe_ignores_the_signal_that_kills_the_scope(self):
        self.assertIn("trap '' TERM INT", self.guard)

    def test_a_scope_that_ran_is_never_called_a_scope_that_did_not_start(self):
        self.assertIn('[ -n "$run_err" ] && [ ! -s "$scope_probe" ]', self.guard)

    def test_the_kernels_own_count_decides_the_reason(self):
        self.assertIn('result="oom-kill"', self.guard)


if __name__ == "__main__":
    unittest.main()
