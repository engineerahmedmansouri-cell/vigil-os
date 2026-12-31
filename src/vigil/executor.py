"""Running a plan, and saying what happened when it stops.

Four rules, each one from something that goes wrong in real installers:

1. The confirmation is the disk's own name, typed. Not a checkbox, no
   autocomplete, and a wrong answer is answered with what was typed and what was
   asked for, not a red border.
2. A failure states the disk's state in plain words: what has been written, what
   has not, and what that means for the machine. Silence after a failure is how
   someone reboots into something broken.
3. Everything the run prints goes to a log file the person can read afterwards,
   and the last screen shows its path.
4. No shell. Every command is an argv list, so nothing in a path or a hostname
   can turn into a second command.

A secret never leaves the process that typed it. `passwd` reads the password on
stdin, so the command line, the command list on screen and the log all show the
command with a note instead of the value; and every line that reaches the log is
scrubbed of the secret first, in case a program echoes something we did not
expect.
"""
import os
import shlex
import shutil
import subprocess
import time

from . import diag

LOG_DIR = "/var/log/vigil"

SECRET_MARK = "********"


def shown(cmd):
    """How a command is written down, wherever it is written down."""
    if isinstance(cmd, dict):
        if "write" in cmd:
            return "write " + cmd["write"]
        if "argv" in cmd:
            return shlex.join(cmd["argv"])
        return "?"
    return shlex.join(cmd)


def confirm_token(disk):
    """What the person has to type: the disk's own name, not a word we chose."""
    return os.path.basename(disk.rstrip("/"))


def check_confirmation(disk, typed):
    """True when what was typed is the disk's name, and a reason when it is not."""
    want = confirm_token(disk)
    got = (typed or "").strip()
    if got == want:
        return True, ""
    if not got:
        return False, "Type the disk's name to continue. It was asked for: %s" % want
    return False, ("That is not this disk. You typed %s, the disk asked for is %s. "
                   "Nothing has been run." % (got, want))


def log_path(when=None):
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(when))
    for base in (LOG_DIR, os.path.expanduser("~/.local/state/vigil"), "/tmp"):
        try:
            os.makedirs(base, exist_ok=True)
            probe = os.path.join(base, ".write-test")
            with open(probe, "w") as fh:
                fh.write("")
            os.unlink(probe)
            return os.path.join(base, "install-%s.log" % stamp)
        except OSError as exc:
            # the fallback chain is deliberate; which link failed is not obvious
            # from the result, and the last one is /tmp, which a person will not
            # think to look in
            diag.warn("vigil-installer", "cannot keep the log in %s" % base, exc)
            continue
    return "/tmp/install-%s.log" % stamp


class Run(object):
    """One execution of a plan. Feed it steps, watch it work or stop."""

    def __init__(self, steps, log=None, on_line=None, secrets=None):
        self.steps = steps
        self.log = log or log_path()
        self.on_line = on_line or (lambda line: None)
        self.secrets = [x for x in (secrets or []) if x]
        for step in steps:
            for cmd in step.get("cmds", []):
                if isinstance(cmd, dict) and cmd.get("stdin"):
                    self.secrets.extend(x for x in cmd["stdin"] if x)
        self.done = []          # (step title, command) that succeeded
        self.not_reached = []   # commands after the failure
        self.failed = None      # {"step", "cmd", "code", "output"}
        self.ok = False

    # -- the log -----------------------------------------------------------
    def _scrub(self, line):
        """No secret reaches the screen or the log, whatever a program prints."""
        for secret in self.secrets:
            if secret and secret in line:
                line = line.replace(secret, SECRET_MARK)
        return line

    def _write(self, line):
        line = self._scrub(line)
        self.on_line(line)
        try:
            with open(self.log, "a") as fh:
                fh.write(line.rstrip("\n") + "\n")
        except OSError as exc:
            # the log is rule 3 of this module: everything the run prints is kept
            # so the person can read it afterwards. If it cannot be written, that
            # has to be said once rather than discovered at the end.
            diag.warn("vigil-installer", "could not write to the log at %s" % self.log, exc)

    def _header(self, text):
        self._write("")
        self._write("== " + text)

    # -- the run -----------------------------------------------------------
    def start(self, dry=False):
        self._write("# VIGIL installer run, %s" % time.strftime("%Y-%m-%d %H:%M:%S"))
        self._write("# log: %s" % self.log)
        if dry:
            self._write("# dry run: commands are printed, nothing is executed")
        flat = []
        for step in self.steps:
            for cmd in step["cmds"]:
                flat.append((step["title"], cmd))
        for index, (title, cmd) in enumerate(flat):
            if self.failed is not None:
                self.not_reached.append((title, cmd))
                continue
            self._header(title)
            if isinstance(cmd, dict) and "write" in cmd:
                self._write("> write %s" % cmd["write"])
                if not dry:
                    try:
                        with open(cmd["write"], "w") as fh:
                            fh.write(cmd["text"])
                    except OSError as exc:
                        self.failed = {"step": title,
                                       "cmd": ["write", cmd["write"]],
                                       "code": 1, "output": str(exc)}
                        self._write("!! could not write %s: %s" % (cmd["write"], exc))
                        continue
                self.done.append((title, ["write", cmd["write"]]))
                continue
            secret_stdin = None
            if isinstance(cmd, dict) and "argv" in cmd:
                self._write("$ " + shlex.join(cmd["argv"])
                            + "   (input on stdin, not shown)")
                secret_stdin = "\n".join(cmd.get("stdin") or []) + "\n"
                if not cmd.get("stdin"):
                    secret_stdin = ""
                cmd = cmd["argv"]
            else:
                self._write("$ " + shlex.join(cmd))
            if dry:
                self.done.append((title, cmd))
                continue
            if not cmd:
                continue
            # Resolve the program first: a missing binary must read as "not on
            # this system" (127), not as a permission problem (126).
            program = cmd[0]
            if not (os.path.isabs(program) and os.path.exists(program)) \
                    and shutil.which(program) is None:
                self.failed = {"step": title, "cmd": cmd, "code": 127,
                               "output": "%s is not on this system" % program}
                self._write("!! %s is not on this system" % program)
                continue
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT,
                                        universal_newlines=True, bufsize=1,
                                        # No controlling terminal: a command
                                        # that asks a question must fail or take
                                        # its default, not wait for a terminal
                                        # nobody is looking at. The installer is
                                        # started from a console, so without
                                        # this one of them will.
                                        start_new_session=True,
                                        # A secret goes in on stdin; everything
                                        # else gets an empty one, so a command
                                        # that asks a question reads end-of-file
                                        # and stops instead of waiting on the
                                        # console the install was started from.
                                        stdin=subprocess.PIPE
                                        if secret_stdin is not None
                                        else subprocess.DEVNULL)
            except FileNotFoundError:
                self.failed = {"step": title, "cmd": cmd, "code": 127,
                               "output": "%s is not on this system" % cmd[0]}
                self._write("!! %s is not on this system" % cmd[0])
                continue
            except PermissionError:
                self.failed = {"step": title, "cmd": cmd, "code": 126,
                               "output": "not permitted"}
                self._write("!! not permitted: this needs root")
                continue
            if secret_stdin is not None:
                try:
                    proc.stdin.write(secret_stdin)
                    proc.stdin.close()
                except OSError as exc:
                    # the password never reached the program that asked for it,
                    # and what follows would fail with a message about something
                    # else entirely. The value itself is never printed.
                    diag.warn("vigil-installer", "could not hand the secret to %s"
                              % shlex.join(cmd), exc)
                    self._write("!! could not hand the secret to %s: %s"
                                % (shlex.join(cmd), exc))
            for line in proc.stdout:
                self._write("   " + line.rstrip("\n"))
            code = proc.wait()
            if code != 0:
                self.failed = {"step": title, "cmd": cmd, "code": code,
                               "output": ""}
                self._write("!! stopped: %s exited %d" % (shlex.join(cmd), code))
            else:
                self.done.append((title, cmd))
        self.ok = self.failed is None
        return self.ok

    # -- what the screen says ----------------------------------------------
    def state_sentence(self, disk, path):
        """The disk's state in plain words, which is the only useful thing to say."""
        if self.ok:
            if not self.done:
                # A plan that carried no commands is a refusal, not an install:
                # installplan says why in its own text. "Written and ready to
                # boot" here was a lie that an empty run told on screen.
                return ("Nothing ran: the plan carried no commands, so nothing "
                        "was written and %s is exactly as it was." % disk)
            return ("Finished. %d commands ran without an error. The machine is "
                    "written and ready to boot." % len(self.done))
        f = self.failed
        ran = len(self.done)
        after = len(self.not_reached)
        if ran == 0:
            return ("Stopped before anything was written: %s failed with %s. The "
                    "disk %s is exactly as it was."
                    % (shown(f["cmd"]), f["code"], disk))
        half = ("%s stopped on %s (exit %s) after %d commands had already run."
                % (path.upper(), shown(f["cmd"]), f["code"], ran))
        if path == "main":
            if ran <= 4:
                return (half + " The disk has been partitioned, and possibly "
                        "formatted, but no system was installed: it will not boot. "
                        "It has to be installed again from the start.")
            return (half + " A system was partly installed and the bootloader was "
                    "not written, so the disk will not boot. Install again from "
                    "the start; do not try to repair this one by hand.")
        if path == "flash":
            return (half + " The stick is unchanged as a live system; the new "
                    "persistence partition may be empty or missing, which costs "
                    "nothing but the space it was given.")
        return (half + " The image file is incomplete and will not boot. Delete it "
                "and start again; the host's own disks were never touched.")

    def report(self):
        lines = []
        lines.append("steps that completed: %d" % len(self.done))
        if self.failed:
            lines.append("failed: %s (exit %s)" % (shown(self.failed["cmd"]),
                                                   self.failed["code"]))
        lines.append("commands not reached: %d" % len(self.not_reached))
        for title, cmd in self.not_reached:
            lines.append("   not run: " + shown(cmd))
        lines.append("log: %s" % self.log)
        return "\n".join(lines)
