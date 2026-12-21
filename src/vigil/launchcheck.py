#!/usr/bin/env python3
"""Launch every tool once, at build time, and record what happened.

The launcher says READY or NOT INSTALLED, and that word has to mean something.
A package that unpacked is not a tool that runs: a missing shared library, a
python module that is not there, or a binary built for another architecture all
produce a file that exists and does nothing. So the build runs every catalogue
command once, non-interactively, and writes one line per command into the image:

    {"command": "dig", "probe": ["-v"], "state": "ok", "rc": 0,
     "first_line": "DiG 9.20.30 ..."}

The launcher reads that file. A command with no line, or with a failed line, is
not ready, and the row says which of the two it is.

What this proves and what it does not: the binary loads, starts, and answers its
own version or help request. It does not prove the tool works against a target,
and nothing here claims that.
"""
import json
import os
import shutil
import subprocess
import sys

RECORD_PATH = "/usr/share/vigil/launch-check.jsonl"
DEFAULT_PROBE = ["--help"]
TIMEOUT = 20


def record_path():
    return os.environ.get("VIGIL_LAUNCH_RECORD") or RECORD_PATH


def load(path=None):
    """The launch record, or None when this machine has none.

    None is not the same as an empty record. No record means the question was
    never asked here (a development machine, a user's own install), and the
    launcher falls back to presence with the footer saying so. An empty or
    partial record means the question was asked and answered, so a missing line
    is a real answer: not measured, not ready.
    """
    path = path or record_path()
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return None
    rec = {}
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        cmd = row.get("command")
        if cmd:
            rec[cmd] = row
    return rec


# The three states are kept apart on purpose. A tool that is not in the image
# and a tool that is in the image but will not start are different facts, and
# only one of them is the build's fault. Collapsing them into "not installed"
# would hide a broken package behind a missing one.
READY = "ready"
FAILED = "failed"
MISSING = "missing"


def verdict(command, present, record):
    """(state, reason) for one command. `present` is which() on this machine.

    state is READY, FAILED or MISSING:
      READY   on the machine, and the build launched it and it answered
      FAILED  on the machine, and the build launched it and it did not answer
      MISSING not on the machine, or never launched by this build
    """
    if not present:
        return MISSING, "not installed on this machine"
    if record is None:
        return READY, "on this machine; no launch record here, so presence only"
    row = record.get(command)
    if row is None:
        return MISSING, "no launch record: this build did not run it, so it is not claimed"
    if row.get("state") == "ok":
        return READY, "launched at build time, exit %s" % row.get("rc", 0)
    if row.get("state") == "absent":
        return MISSING, "not in the image the build made"
    return FAILED, "installed, but it did not start (exit %s): %s" % (
        row.get("rc", "?"), (row.get("first_line") or "no output")[:120])


def probe_for(command, probes):
    args = probes.get(command)
    if isinstance(args, list):
        return list(args)
    return list(DEFAULT_PROBE)


def first_line(text):
    for line in (text or "").splitlines():
        line = line.strip()
        if line:
            return line[:300]
    return ""


# A probe that is wrong for the tool would otherwise read as a broken tool. These
# are the fallbacks tried before a failure is believed; they are all "print what
# you are", so a tool that answers any of them has started.
FALLBACK_PROBES = [["--help"], ["-h"], ["-V"]]


def check(command, probes):
    """Run one command once, retrying with generic probes before failing.

    Returns a record row. The retry is deliberate: the point of the record is
    whether the binary starts, not whether the probe list guessed its flag.
    """
    path = shutil.which(command)
    if not path:
        return {"command": command, "probe": [], "state": "absent", "rc": None,
                "first_line": ""}
    for args in [probe_for(command, probes)] + [p for p in FALLBACK_PROBES
                                                if p != probe_for(command, probes)]:
        row = _run(path, command, args)
        if row["state"] == "ok":
            return row
        last = row
    return last


def _run(path, command, args):
    try:
        done = subprocess.run([path] + args, capture_output=True, text=True,
                              timeout=TIMEOUT, stdin=subprocess.DEVNULL)
        rc = done.returncode
        out = (done.stdout or "") + (done.stderr or "")
    except subprocess.TimeoutExpired:
        return {"command": command, "probe": args, "state": "failed", "rc": None,
                "first_line": "no answer within %d seconds" % TIMEOUT}
    except OSError as exc:
        return {"command": command, "probe": args, "state": "failed", "rc": None,
                "first_line": "could not start: %s" % exc}
    # 126 and 127 are "cannot execute" and "not found"; a shared-library failure
    # shows up in the text. Any of those is a tool that does not run, whatever
    # exit code it managed.
    text = out.lower()
    broken = rc in (126, 127) or "error while loading shared libraries" in text \
        or "cannot execute" in text or "no module named" in text
    return {"command": command, "probe": args,
            "state": "failed" if broken else "ok",
            "rc": rc, "first_line": first_line(out)}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    def opt(name, default=None):
        if name in argv:
            return argv[argv.index(name) + 1]
        return default
    record = opt("--record", RECORD_PATH)
    catalogue = opt("--catalogue")
    probes_path = opt("--probes")
    if not catalogue:
        print("launchcheck: --catalogue is required", file=sys.stderr)
        return 2
    with open(catalogue, encoding="utf-8") as fh:
        tools = json.load(fh).get("tools", [])
    probes = {}
    if probes_path and os.path.exists(probes_path):
        with open(probes_path, encoding="utf-8") as fh:
            probes = json.load(fh).get("probes", {})
    seen, rows = set(), []
    for t in tools:
        cmd = t.get("command") or t.get("name")
        if not cmd or cmd in seen:
            continue
        seen.add(cmd)
        rows.append(check(cmd, probes))
    os.makedirs(os.path.dirname(record), exist_ok=True)
    with open(record, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    ok = [r for r in rows if r["state"] == "ok"]
    absent = [r for r in rows if r["state"] == "absent"]
    failed = [r for r in rows if r["state"] == "failed"]
    print("launchcheck: %d ok, %d absent, %d failed of %d catalogue commands"
          % (len(ok), len(absent), len(failed), len(rows)))
    for r in failed:
        print("launchcheck: FAILED %s (%s): %s"
              % (r["command"], " ".join(r["probe"]) or "-", r["first_line"]))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
