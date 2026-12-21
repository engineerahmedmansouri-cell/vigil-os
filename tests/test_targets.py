#!/usr/bin/env python3
"""Which devices may be offered as install targets, and why the rest may not.

The rule exists because null_blk accepts an install, reports success and keeps
nothing; a person loses an evening to that. So the rule is a function, and it is
checked here rather than trusted to a filter someone wrote once.

    python3 tests/test_targets.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from vigil import installplan  # noqa: E402

PASS, FAIL = [], []
GB = 1000 ** 3


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print("%s %s%s" % ("PASS" if cond else "FAIL", name,
                       ("  - " + str(detail)) if detail and not cond else ""))


def main():
    for name, why in (("nullb0", "kernel test device"), ("loop0", "loop"),
                      ("zram0", "compressed memory"), ("ram0", "memory"),
                      ("sr0", "optical"), ("nbd0", "network block"),
                      ("dm-0", "device-mapper")):
        reason = installplan.target_reason(name, 256 * GB)
        check("%s is not offered" % name, reason is not None, reason)
        check("%s says why in words" % name, why in (reason or ""), reason)

    check("a zero-size disk is not offered",
          installplan.target_reason("sdz", 0) is not None)
    check("a real disk is offered",
          installplan.target_reason("nvme0n1", 512 * GB) is None)
    check("a stick is offered",
          installplan.target_reason("sdb", 32 * GB) is None)

    # The rule must be the only place this decision lives: the installer reads
    # /sys/block and asks it, rather than carrying its own list of prefixes.
    src = open(os.path.join(HERE, "..", "src", "vigil", "installer.py")).read()
    check("the installer asks the rule instead of filtering itself",
          "installplan.target_reason" in src
          and "startswith((\"loop\"" not in src)

    # The account step creates the group before the user who needs it.
    steps = installplan.main_plan("/dev/nvme0n1", tree_root="/tmp/none",
                                  account={"user": "ahmed", "password": "x" * 12})
    acct = [s for s in steps if s["title"].startswith("Create the account")][0]
    flat = [c for c in acct["cmds"]]
    group_at = next(i for i, c in enumerate(flat)
                    if isinstance(c, list) and "groupadd" in c)
    user_at = next(i for i, c in enumerate(flat)
                   if isinstance(c, list) and "useradd" in c)
    check("the sudo group is created before the user", group_at < user_at,
          (group_at, user_at))
    check("and it is created idempotently", "-f" in flat[group_at], flat[group_at])

    # The plan asserts its own dependency: sudo has to be in the list it installs,
    # or the account it makes cannot administer anything.
    ok, why = installplan.check_admin_packages(os.path.join(HERE, ".."))
    check("the tree's own package list includes sudo", ok, why)
    check("and the assertion names it", "sudo" in (why or "sudo"), why)

    import shutil
    import tempfile
    tmp = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(tmp, "configs", "desktop"))
        with open(os.path.join(tmp, "configs", "desktop",
                               "packages-desktop.txt"), "w") as fh:
            fh.write("xfce4-panel\n")
        r = installplan.plan("main", "/dev/nvme0n1", tree_root=tmp,
                             account={"user": "ahmed", "password": "x" * 12})
        check("a list without sudo refuses the plan", not r["ok"], r)
        check("and says what would go wrong", "become root" in r.get("why", ""), r)
        with open(os.path.join(tmp, "configs", "desktop",
                               "packages-desktop.txt"), "w") as fh:
            fh.write("xfce4-panel\nsudo\n")
        r = installplan.plan("main", "/dev/nvme0n1", tree_root=tmp,
                             account={"user": "ahmed", "password": "x" * 12})
        check("a list with sudo builds the plan", r["ok"], r)
    finally:
        shutil.rmtree(tmp)

    print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
