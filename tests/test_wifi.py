"""The wireless part of the network panel, tested against a fake nmcli.

Wi-Fi is the one surface that cannot be measured by reading a file: joining a
network is a conversation with a manager. So the code that parses that
conversation is tested here, with a script standing in for nmcli, because the
parsing is where this goes wrong quietly - an SSID with a colon in it, a hidden
network, a manager that is not installed at all.
"""
import os
import stat
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from vigil import network  # noqa: E402


class FakeNmcli(object):
    """A script on PATH that answers like nmcli, or refuses like one."""

    def __init__(self, stdout="", stderr="", code=0):
        self.stdout, self.stderr, self.code = stdout, stderr, code
        self.dir = tempfile.mkdtemp()
        path = os.path.join(self.dir, "nmcli")
        with open(path, "w") as fh:
            fh.write("#!/bin/sh\n")
            fh.write("cat <<'OUT'\n%s\nOUT\n" % self.stdout)
            if self.stderr:
                fh.write("cat >&2 <<'ERR'\n%s\nERR\n" % self.stderr)
            fh.write("exit %d\n" % self.code)
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)

    def __enter__(self):
        self.old = os.environ.get("PATH", "")
        os.environ["PATH"] = self.dir + os.pathsep + self.old
        return self

    def __exit__(self, *_exc):
        os.environ["PATH"] = self.old


class TheScanIsParsedAsItIsWritten(unittest.TestCase):
    def test_a_colon_in_the_name_does_not_split_it(self):
        line = r"*:Cafe\: Guest:72:WPA2"
        self.assertEqual(["*", "Cafe: Guest", "72", "WPA2"],
                         network._split_escaped(line))

    def test_a_plain_line_splits_into_four(self):
        self.assertEqual(["", "Home", "48", "WPA2"],
                         network._split_escaped(":Home:48:WPA2"))

    def test_networks_come_back_named_and_ordered(self):
        listing = "\n".join([
            " :Far:20:WPA2",
            "*:Home:64:WPA2",
            " :Near:88:WPA2",
        ])
        with FakeNmcli(listing):
            nets, why = network.wifi_networks()
        self.assertIsNone(why)
        self.assertEqual(["Home", "Near", "Far"], [n["ssid"] for n in nets])
        self.assertTrue(nets[0]["in_use"])
        self.assertEqual(88, nets[1]["signal"])
        self.assertEqual("WPA2", nets[1]["security"])

    def test_a_hidden_network_is_skipped_rather_than_named_empty(self):
        with FakeNmcli(" : :30:WPA2\n :Real:40:WPA2"):
            nets, _why = network.wifi_networks()
        self.assertEqual(["Real"], [n["ssid"] for n in nets])

    def test_the_same_name_twice_is_one_network(self):
        with FakeNmcli(" :Home:40:WPA2\n :Home:70:WPA2"):
            nets, _why = network.wifi_networks()
        self.assertEqual(1, len(nets))

    def test_an_open_network_says_open(self):
        with FakeNmcli(" :Airport:50:"):
            nets, _why = network.wifi_networks()
        self.assertEqual("open", nets[0]["security"])

    def test_a_manager_that_is_not_installed_says_so(self):
        with FakeNmcli("", "Error: not running", code=8):
            nets, why = network.wifi_networks()
        self.assertEqual([], nets)
        self.assertIn("Error: not running", why)

    def test_no_manager_at_all_is_a_sentence_not_an_empty_list(self):
        old = os.environ.get("PATH", "")
        os.environ["PATH"] = "/nonexistent"
        try:
            nets, why = network.wifi_networks()
        finally:
            os.environ["PATH"] = old
        self.assertEqual([], nets)
        self.assertIn("no wireless manager", why)


class JoiningSaysWhatHappened(unittest.TestCase):
    def test_a_successful_join_names_the_network(self):
        with FakeNmcli("Device 'wlan0' successfully activated"):
            ok, message = network.wifi_connect("Home", "secret")
        self.assertTrue(ok)
        self.assertIn("Home", message)

    def test_a_refused_password_is_quoted_back(self):
        with FakeNmcli("", "Error: 802-11-wireless-security.psk: secrets were required",
                       code=4):
            ok, message = network.wifi_connect("Home", "wrong")
        self.assertFalse(ok)
        self.assertIn("secrets were required", message)


if __name__ == "__main__":
    unittest.main()
