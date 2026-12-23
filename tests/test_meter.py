"""The panel's meter has to be a measurement, and the first call has to say so.

net was left out of this line for a year on the grounds that a rate needs a
previous sample. The previous sample lives in a small file now, and the first call
after a boot prints "net --" rather than a rate computed from nothing.
"""
import os
import subprocess
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
METER = os.path.join(ROOT, "configs", "desktop", "usr", "local", "bin", "vigil-meter")


def run(state):
    env = dict(os.environ)
    env["VIGIL_METER_STATE"] = state
    return subprocess.run(["sh", METER], capture_output=True, text=True,
                          timeout=20, env=env).stdout.strip()


class TheMeter(unittest.TestCase):
    def test_it_prints_load_mem_swap_and_net(self):
        state = os.path.join(tempfile.mkdtemp(prefix="meter-"), "state")
        line = run(state)
        for key in ("load ", "mem ", "swap ", "net "):
            self.assertIn(key, line)

    def test_the_first_call_does_not_invent_a_rate(self):
        state = os.path.join(tempfile.mkdtemp(prefix="meter-"), "state")
        self.assertIn("net --", run(state))

    def test_the_second_call_has_a_window_to_measure_over(self):
        state = os.path.join(tempfile.mkdtemp(prefix="meter-"), "state")
        run(state)
        time.sleep(1)
        second = run(state)
        self.assertNotIn("net --", second)
        self.assertIn("/s", second)

    def test_a_nonsense_state_file_is_not_a_number(self):
        path = tempfile.mkdtemp(prefix="meter-")
        state = os.path.join(path, "state")
        with open(state, "w") as fh:
            fh.write("not-a-number not-a-number\n")
        line = run(state)
        self.assertIn("net --", line)


if __name__ == "__main__":
    unittest.main()
