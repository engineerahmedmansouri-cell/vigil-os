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


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--disk", required=True)
    ap.add_argument("--tree", default=KIT)
    ap.add_argument("--confirm", required=True,
                    help="what the person would type; the disk's own name to proceed")
    ap.add_argument("--log", required=True)
    ap.add_argument("--size-gb", type=float, default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    if not os.path.exists(args.disk):
        print("driver: %s does not exist" % args.disk, file=sys.stderr)
        return 2

    ok, why = executor.check_confirmation(args.disk, args.confirm)
    print("driver: confirmation for %s: %s" % (args.disk, "accepted" if ok else "REFUSED"))
    if not ok:
        print("driver: %s" % why)
        return 1

    steps = installplan.main_plan(args.disk, size_gb=args.size_gb, tree_root=args.tree)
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
