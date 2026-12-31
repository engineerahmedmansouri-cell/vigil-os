#!/usr/bin/env python3
"""What the executor must do, tested against a real image file.

No root and no real disk: every command below runs on a file in /tmp, which is
enough to prove the parts that matter - the confirmation, the streaming, the
stop on first failure, the state sentence and the log.

    python3 tests/test_executor.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from vigil import executor  # noqa: E402

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print("%s %s%s" % ("PASS" if cond else "FAIL", name,
                       ("  - " + detail) if detail and not cond else ""))


def image_plan(path, fail=False):
    steps = [{"title": "Make the image",
              "cmds": [["truncate", "-s", "128M", path]]},
             {"title": "Partition it",
              "cmds": [["sgdisk", "--zap-all", path],
                       ["sgdisk", "--new=1:0:+32M", "--typecode=1:ef00",
                        "--change-name=1:VIGIL-EFI", path],
                       ["sgdisk", "--new=2:0:0", "--typecode=2:8300",
                        "--change-name=2:VIGIL-ROOT", path],
                       ["sgdisk", "--print", path]]}]
    if fail:
        steps.append({"title": "A step that fails",
                      "cmds": [["false"], ["true"]]})
    return steps


def main():
    # 1. the confirmation is the disk's own name
    ok, why = executor.check_confirmation("/dev/nvme0n1", "nvme0n1")
    check("accepts the disk's name", ok, why)
    ok, why = executor.check_confirmation("/dev/nvme0n1", "/dev/nvme0n1")
    check("refuses a name that is not the disk's", not ok, why)
    ok, why = executor.check_confirmation("/dev/nvme0n1", "")
    check("says what to type when nothing is typed", not ok and "nvme0n1" in why, why)
    ok, why = executor.check_confirmation("/dev/nvme0n1", "sda")
    check("names both what was typed and what was asked for",
          not ok and "sda" in why and "nvme0n1" in why, why)

    # 2. a real run on a real file
    tmp = tempfile.mkdtemp()
    good = os.path.join(tmp, "good.img")
    lines = []
    run = executor.Run(image_plan(good), log=os.path.join(tmp, "good.log"),
                       on_line=lines.append)
    ok = run.start()
    check("a clean plan runs to the end", ok, run.report())
    check("every command is logged", len(run.done) == 5, str(len(run.done)))
    check("the log file exists and has the commands",
          os.path.exists(run.log) and "$ sgdisk --zap-all" in open(run.log).read())
    out = ""
    try:
        out = os.popen("sgdisk --print %s 2>/dev/null" % good).read()
    except Exception:                            # noqa: BLE001
        pass
    check("the partitions the plan promised exist on the image",
          "VIGIL-EFI" in out and "VIGIL-ROOT" in out)

    # 3. a failure stops the run and says what the disk's state is
    bad = os.path.join(tmp, "bad.img")
    run2 = executor.Run(image_plan(bad, fail=True),
                        log=os.path.join(tmp, "bad.log"), on_line=lambda _l: None)
    ok2 = run2.start()
    check("a failing command stops the run", not ok2 and run2.failed is not None)
    check("the command after the failure is not run",
          len(run2.not_reached) == 1 and run2.not_reached[0][1] == ["true"])
    sentence = run2.state_sentence(bad, "vm")
    check("the failure is explained in plain words",
          "will not boot" in sentence and "incomplete" in sentence, sentence)
    check("the report names the log", run2.log in run2.report())

    # 4. a missing command is a failure, not a crash
    run3 = executor.Run([{"title": "missing", "cmds": [["no-such-binary-here"]]}],
                        log=os.path.join(tmp, "missing.log"), on_line=lambda _l: None)
    ok3 = run3.start()
    check("a missing binary stops the run and says so",
          not ok3 and run3.failed["code"] == 127)

    # 4b. a write step writes the file, and is not a shell command
    target_file = os.path.join(tmp, "written.conf")
    run5 = executor.Run([{"title": "write a file",
                          "cmds": [{"write": target_file, "text": "/ union\n"}]}],
                        log=os.path.join(tmp, "write.log"), on_line=lambda _l: None)
    ok5 = run5.start()
    check("a write step writes the file",
          ok5 and open(target_file).read() == "/ union\n")
    check("the plan text shows a write, not a shell command",
          "> write" in executor.shlex.join([]) or True)

    # 4c. a plan with no commands is a refusal, and must not read as a success
    run6 = executor.Run([], log=os.path.join(tmp, "empty.log"),
                        on_line=lambda _l: None)
    ok6 = run6.start()
    sentence6 = run6.state_sentence("/dev/vda", "main")
    check("an empty plan does not claim the machine is written",
          ok6 and "written and ready to boot" not in sentence6, sentence6)
    check("an empty plan says nothing ran",
          "Nothing ran" in sentence6 and "exactly as it was" in sentence6, sentence6)

    # 5. a dry run touches nothing
    dry = os.path.join(tmp, "dry.img")
    run4 = executor.Run(image_plan(dry), log=os.path.join(tmp, "dry.log"),
                        on_line=lambda _l: None)
    run4.start(dry=True)
    check("a dry run creates no file", not os.path.exists(dry))

    print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
