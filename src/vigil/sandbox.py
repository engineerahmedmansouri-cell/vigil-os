"""A lab: a place to run a tool where it cannot reach the rest of the machine.

The point of a security distro is not only that the tools are there. It is that
a tool you do not trust - a decompiler, a sample, a script off the internet - has
somewhere to run that is not your home directory. This is that place, and it is
deliberately small: a directory per lab, a home of its own inside it, and the
network taken away when the kernel allows it.

What it is not: a virtual machine. There is no guest kernel and no snapshot you
can roll back to. A tool that escapes a user namespace escapes this. It is one
layer, it says so in `docs/LABS.md`, and the sentence it prints on screen says
which layers were actually in force for that run, because a sandbox that silently
runs without its network layer is worse than no sandbox at all.
"""
import json
import os
import shutil
import subprocess
import time

NAME_OK = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-"
MARKER = "lab.json"

_net_probe = None


def lab_root():
    """Where labs live: under the user's own directory, never under /tmp.

    /tmp is cleared at boot, and a lab is something a person expects to find
    again tomorrow."""
    base = os.environ.get("VIGIL_LAB_ROOT")
    if base:
        return base
    return os.path.join(os.path.expanduser("~"), "VIGIL", "labs")


def valid_name(name):
    """A lab name is a directory name, so it is checked like one.

    No slashes, no leading dot, no empty string: ".." and "/etc" are the two
    names that would turn "delete this lab" into something else entirely."""
    if not isinstance(name, str) or not name:
        return False
    if len(name) > 64 or name.startswith("."):
        return False
    return all(ch in NAME_OK for ch in name)


def path_of(name):
    if not valid_name(name):
        raise ValueError("not a lab name: %r" % (name,))
    return os.path.join(lab_root(), name)


def network_allowed():
    """Can an unprivileged user namespace take the network away, here?

    Asked once and remembered: `unshare --net true` either works or it does not,
    and asking before every run would double the cost of starting a tool. On a
    kernel with unprivileged user namespaces disabled the answer is no, and the
    run still happens - with its own home, and with a sentence saying the network
    layer was not in force."""
    global _net_probe
    if _net_probe is not None:
        return _net_probe
    try:
        rc = subprocess.run(["unshare", "--user", "--map-root-user", "--net", "true"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            timeout=10).returncode
        _net_probe = (rc == 0)
    except (OSError, subprocess.SubprocessError):
        _net_probe = False
    return _net_probe


def reset_probe():
    """Forget the cached answer. Used by the tests and after a kernel change."""
    global _net_probe
    _net_probe = None


def create(name, tool=""):
    """Make a lab. Returns (ok, sentence)."""
    if not valid_name(name):
        return False, ("%r is not a lab name: letters, digits, dot, dash and "
                       "underscore only" % (name,))
    root = path_of(name)
    if os.path.isdir(root):
        return False, "lab %s already exists at %s" % (name, root)
    try:
        os.makedirs(os.path.join(root, "home"), mode=0o700)
        os.makedirs(os.path.join(root, "work"), mode=0o700)
        with open(os.path.join(root, MARKER), "w", encoding="utf-8") as fh:
            json.dump({"name": name, "created": int(time.time()), "tool": tool}, fh)
    except OSError as exc:
        return False, "could not create lab %s: %s" % (name, exc.strerror or exc)
    return True, "lab %s created at %s" % (name, root)


def _read_marker(root):
    try:
        with open(os.path.join(root, MARKER), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _size(root):
    total = 0
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, fn))
            except OSError:
                pass
    return total


def labs():
    """Every lab, newest first. A directory without a marker is not a lab: this
    reads only what it made, so a stray folder is never listed as one."""
    root = lab_root()
    out = []
    try:
        entries = sorted(os.listdir(root))
    except OSError:
        return out
    for name in entries:
        full = os.path.join(root, name)
        if not valid_name(name) or not os.path.isdir(full):
            continue
        marker = _read_marker(full)
        if not marker:
            continue
        out.append({
            "name": name,
            "path": full,
            "created": marker.get("created"),
            "tool": marker.get("tool") or "",
            "size": _size(full),
        })
    out.sort(key=lambda lab: lab.get("created") or 0, reverse=True)
    return out


def destroy(name):
    """Delete a lab and everything the tool wrote into it."""
    if not valid_name(name):
        return False, ("%r is not a lab name: refusing to delete anything else" % (name,))
    root = path_of(name)
    if not os.path.isdir(root):
        return False, "no lab named %s" % name
    # the last guard: never remove a path that is not a direct child of the root
    if os.path.dirname(os.path.abspath(root)) != os.path.abspath(lab_root()):
        return False, "refusing to delete %s: it is not inside %s" % (root, lab_root())
    try:
        shutil.rmtree(root)
    except OSError as exc:
        return False, "could not delete lab %s: %s" % (name, exc.strerror or exc)
    return True, "lab %s deleted" % name


def plan(name, argv):
    """The exact command that runs `argv` inside lab `name`.

    Kept as a pure function so the test can read the answer instead of running
    something: HOME and the working directory are inside the lab, the real home
    is not on any path the tool is given, and the network is taken away only when
    the kernel will actually do it."""
    root = path_of(name)
    home = os.path.join(root, "home")
    work = os.path.join(root, "work")
    inner = list(argv)
    prefix = []
    if network_allowed():
        prefix = ["unshare", "--user", "--map-root-user", "--net", "--"]
    env = {
        "HOME": home,
        "PWD": work,
        "TMPDIR": os.path.join(work, "tmp"),
        "XDG_CONFIG_HOME": os.path.join(home, ".config"),
        "XDG_CACHE_HOME": os.path.join(home, ".cache"),
        "XDG_DATA_HOME": os.path.join(home, ".local", "share"),
        "XDG_RUNTIME_DIR": os.path.join(work, "run"),
    }
    return {"argv": prefix + inner, "cwd": work, "env": env,
            "network": "off" if prefix else "on",
            "path": root}


def sentence(p):
    """What was actually in force, said the same way every time."""
    if p["network"] == "off":
        return ("ran inside lab %s with no network and a home of its own"
                % os.path.basename(p["path"]))
    return ("ran inside lab %s with a home of its own; the network was NOT "
            "taken away - this kernel will not give an unprivileged user "
            "namespace a network of its own" % os.path.basename(p["path"]))


def run(name, argv, tool=""):
    """Create the lab if it is not there, then run `argv` inside it.

    Returns (returncode, sentence). The tool's own exit code is passed through
    untouched: a lab changes where a tool runs, not whether it worked."""
    if not valid_name(name):
        return 2, "%r is not a lab name" % (name,)
    root = path_of(name)
    if not os.path.isdir(root):
        ok, why = create(name, tool)
        if not ok:
            return 2, why
    p = plan(name, argv)
    for key in ("TMPDIR", "XDG_RUNTIME_DIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
                "XDG_DATA_HOME"):
        try:
            os.makedirs(p["env"][key], mode=0o700, exist_ok=True)
        except OSError:
            pass
    env = dict(os.environ)
    env.update(p["env"])
    # resolved here, not left to execvp: on a host whose PATH holds a directory
    # this user cannot search, a missing tool comes back as EACCES and would be
    # reported as a permission problem on a file that does not exist
    name = argv[0] if argv else ""
    if not name:
        return 2, "nothing to run"
    if not shutil.which(name, path=env.get("PATH")):
        return 127, "%s is not installed" % name
    try:
        rc = subprocess.call(p["argv"], cwd=p["cwd"], env=env)
    except PermissionError:
        return 126, "could not execute %s: permission denied" % name
    except FileNotFoundError:
        return 127, "%s is not installed" % name
    except OSError as exc:
        return 126, "could not start %s: %s" % (name, exc.strerror or exc)
    return rc, sentence(p)
