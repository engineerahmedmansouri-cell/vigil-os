#!/usr/bin/env python3
"""Drive the installer's own plan and executor against one disk, headlessly.

The installer's window is not what is being proved here. What is being proved is
the part underneath it: the plan it builds, the confirmation it enforces, the
executor that runs the plan and the sentence it leaves when a command fails. This
driver calls exactly those functions, so a green run means the same code that
sits behind the window did the work.

    install-drive.py --disk /dev/loop0 --tree . --confirm loop0 --log /tmp/x.log
    install-drive.py --disk /dev/loop0 --tree . --confirm WRONG  # must refuse

Exit codes: 0 ran to the end, 1 refused or failed, 2 bad usage.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(KIT, "src"))

from vigil import executor, installplan  # noqa: E402

# a throwaway password for a throwaway image; it is in the file, not on a
# command line, so it cannot be read out of a process list
TEST_PASSWORD = "vigil-test-only"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--disk", required=True)
    ap.add_argument("--tree", default=KIT)
    ap.add_argument("--confirm", required=True,
                    help="what the person would type; the disk's own name to proceed")
    ap.add_argument("--log", required=True)
    ap.add_argument("--size-gb", type=float, default=None)
    ap.add_argument("--dry-run", action="store_true")
    # the plan refuses to build a main plan with no account, so the proof has to
    # name one. This is a throwaway disk in CI and the password is a literal in
    # this file, not an argument, so it never appears in a process list.
    ap.add_argument("--account-user", default="vigil")
    ap.add_argument("--vendor-dir", default=None,
                    help="where the pinned tools Debian does not package are, "
                         "when this machine has no medium to read them from")
    # which bootloader the plan writes. The installer asks the machine
    # (/sys/firmware/efi); this driver runs on a machine that is neither, so it
    # has to be told, and the BIOS case is a case worth proving.
    ap.add_argument("--firmware", choices=["efi", "bios"], default="efi",
                    help="the firmware the disk will be booted by")
    ap.add_argument("--debs-dir", default=None,
                    help="where the built vigil-*.deb files are; the plan refuses "
                         "without them, because the installed machine would have "
                         "our configuration and nothing that reads it")
    args = ap.parse_args(argv)

    if not os.path.exists(args.disk):
        print("driver: %s does not exist" % args.disk, file=sys.stderr)
        return 2

    ok, why = executor.check_confirmation(args.disk, args.confirm)
    print("driver: confirmation for %s: %s" % (args.disk, "accepted" if ok else "REFUSED"))
    if not ok:
        print("driver: %s" % why)
        return 1

    # plan() is the door the window uses, and it is where a disk too small to
    # hold the system, or a disk the running machine is using, is refused. The
    # driver goes through the same door: a proof that calls main_plan directly
    # would be proving a path no person can reach.
    result = installplan.plan("main", args.disk, size_gb=args.size_gb,
                             tree_root=args.tree,
                             account={"user": args.account_user,
                                      "password": TEST_PASSWORD},
                             efi=(args.firmware == "efi"),
                             **({"deb_dir": args.debs_dir} if args.debs_dir else {}),
                             **({"vendor_dir": args.vendor_dir} if args.vendor_dir else {}))
    if not result.get("ok"):
        print("driver: REFUSED, nothing was run: %s" % result.get("why"))
        return 1
    steps = result["steps"]
    print("driver: %d steps, %d commands"
          % (len(steps), sum(len(s.get("cmds") or []) for s in steps)))
    for s in steps:
        print("  - %s (%d commands)" % (s["title"], len(s.get("cmds") or [])))

    run = executor.Run(steps, log=args.log, on_line=lambda line: print(line, end=""))
    if args.dry_run:
        print("driver: dry run, nothing executed")
        return 0
    ok = run.start()
    print("driver: %s" % ("finished" if ok else "stopped"))
    if not ok:
        print("driver: %s" % run.state_sentence(args.disk, "main"))
    print("driver: log at %s" % run.log)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
