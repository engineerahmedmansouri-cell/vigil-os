#!/usr/bin/env python3
"""The account step: rules, the gate, and the secret that never gets written.

Three things are being checked here, and only the first is cosmetic:

1. A wrong account is refused with a reason, before any command exists.
2. The password is never an argument, never in the plan text, and never in the
   log - not even if a program prints it back.
3. A system install is not planned at all without an account, because a machine
   nobody can log into is not an installed machine.

    python3 tests/test_account.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from vigil import executor, installplan  # noqa: E402

PASS, FAIL = [], []
PW = "a-secret-that-must-not-be-written"


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print("%s %s%s" % ("PASS" if cond else "FAIL", name,
                       ("  - " + str(detail)) if detail and not cond else ""))


def main():
    ok, why = installplan.check_account("ahmed", PW, PW)
    check("a good account passes", ok, why)

    ok, why = installplan.check_account("ahmed", PW, "something else")
    check("a mismatch is refused", not ok, why)
    check("and says nothing has been written", "Nothing has been written" in why, why)

    ok, why = installplan.check_account("", PW, PW)
    check("no username is refused", not ok, why)
    ok, why = installplan.check_account("root", PW, PW)
    check("root is refused as a login name", not ok, why)
    ok, why = installplan.check_account("Ahmed", PW, PW)
    check("capitals are refused", not ok, why)
    ok, why = installplan.check_account("9ahmed", PW, PW)
    check("a leading digit is refused", not ok, why)
    ok, why = installplan.check_account("ahmed", "short", "short")
    check("a password under eight characters is refused", not ok, why)

    # -- the plan refuses without an account ------------------------------
    r = installplan.plan("main", "/dev/nvme0n1")
    check("no account, no main plan", not r["ok"], r)
    check("and the refusal explains itself", "log into" in r.get("why", ""), r)

    acct = {"user": "ahmed", "password": PW}
    # The real tree root, because the plan also asserts its own package list.
    r = installplan.plan("main", "/dev/nvme0n1",
                         tree_root=os.path.join(HERE, ".."), account=acct)
    check("with an account the main plan builds", r["ok"], r)

    text = installplan.as_text(r)
    check("the plan text never contains the password", PW not in text)
    check("the plan shows passwd with a note instead",
          "passwd ahmed" in text and "stdin" in text, text[:200])
    check("the plan locks root", "passwd -l root" in text)
    check("the plan puts the user in sudo", "-G sudo ahmed" in text)
    check("the plan copies the installed set, not the live one",
          "configs/desktop/." in text and "desktop-live/." not in text)

    steps = r["steps"]
    titles = [s["title"] for s in steps]
    check("the account step comes before the tree is copied",
          titles.index("Create the account you will log in with")
          < titles.index("Put VIGIL on it"), titles)

    # -- the executor -----------------------------------------------------
    log = tempfile.mktemp(suffix=".log")
    run = executor.Run(steps, log=log, secrets=[PW])
    run.start(dry=True)
    body = open(log).read()
    check("a dry run writes a log", bool(body))
    check("the log never contains the password", PW not in body)
    check("the log shows the command and the note",
          "passwd ahmed" in body and "input on stdin, not shown" in body)
    check("the run reports ok in dry mode", run.ok, run.failed)
    os.unlink(log)

    # A program that echoes the secret must not get it into the log either.
    log2 = tempfile.mktemp(suffix=".log")
    loud = [{"title": "loud", "why": "a program printing what it was given",
             "cmds": [["/bin/sh", "-c", "echo " + PW]]}]
    run2 = executor.Run(loud, log=log2, secrets=[PW])
    run2.start()
    body2 = open(log2).read()
    check("a program that echoes it is scrubbed", PW not in body2, body2)
    check("the scrub leaves a mark", executor.SECRET_MARK in body2, body2)
    os.unlink(log2)

    print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
