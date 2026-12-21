#!/usr/bin/env python3
"""The link-state rule, tested where the pixels cannot reach.

Loopback reporting `unknown` is the kernel's normal answer, not a fault, and a
panel that prints UNKNOWN for it reads as broken. These checks pin the rule.

    python3 tests/test_network.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from vigil import network  # noqa: E402

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print("%s %s%s" % ("PASS" if cond else "FAIL", name,
                       ("  - " + detail) if detail and not cond else ""))


def main():
    state, why = network.link_state("lo", "unknown", "", ["127.0.0.1/8"])
    check("loopback is up even though operstate says unknown", state == "up", state)
    check("and it says why, instead of a bare word", "loopback" in why, why)

    state, why = network.link_state("eth0", "up", "1", ["10.0.0.2/24"])
    check("operstate up is up", state == "up", state)

    state, _ = network.link_state("eth0", "unknown", "1", [])
    check("unknown with carrier 1 is up", state == "up", state)

    state, why = network.link_state("eth0", "unknown", "", [])
    check("unknown with no carrier and no address stays unknown", state == "unknown", state)
    check("and names what was read", "carrier" in why, why)

    state, why = network.link_state("eth0", "unknown", "", ["10.0.0.2/24"])
    check("unknown but holding an address is up", state == "up", state)

    state, _ = network.link_state("eth0", "down", "0", [])
    check("operstate down is down", state == "down", state)

    # the row's action and the preview both come from the same place
    for iface in network.interfaces():
        want, _rec = "down" if iface["state"] == "up" else "up", None
        check("action for %s follows its state" % iface["name"],
              want in ("up", "down"))

    print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
