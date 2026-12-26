"""Tool catalogue: one source of truth for the CLI, the panel and the docs.

Each entry names the Kali package it installs from and the command it runs.
Nothing here downloads from anywhere except the pinned Kali repository.
"""
import json
import os
import shutil
import subprocess

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "tools.json")


def catalog():
    with open(DATA, encoding="utf-8") as fh:
        return json.load(fh)


def categories(tools=None):
    tools = tools or catalog()["tools"]
    seen = []
    for t in tools:
        if t["category"] not in seen:
            seen.append(t["category"])
    return seen


def search(term, tools=None):
    tools = tools or catalog()["tools"]
    term = term.lower()
    return [t for t in tools
            if term in t["name"].lower() or term in t["description"].lower()
            or term in t["category"].lower()]


def find(name, tools=None):
    for t in tools or catalog()["tools"]:
        if t["name"] == name:
            return t
    return None


# The directories Debian puts root-only binaries in. They are not on a normal
# user's PATH, and seven catalogue tools live there: the menu said NOT INSTALLED
# for john, lynis, cryptsetup, arp-scan, netdiscover, hping3 and chkrootkit on
# iso-20261226-2257 while all seven were installed. A tool that needs root should
# say so; it should not disappear.
ROOT_DIRS = ("/usr/local/sbin", "/usr/sbin", "/sbin")


def binary(tool):
    """Where the tool's command is: the user's PATH first, then the root-only
    directories. None when it is not on the machine at all."""
    name = tool["command"].split()[0]
    found = shutil.which(name)
    if found:
        return found
    for d in ROOT_DIRS:
        candidate = os.path.join(d, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def needs_root(tool):
    """Installed, but only where a normal user's PATH does not reach."""
    path = binary(tool)
    return bool(path) and os.path.dirname(path) in ROOT_DIRS


def installed(tool):
    return shutil.which(tool["command"].split()[0]) is not None


def install(tool, dry_run=False):
    pkg = tool["package"]
    # The `--` is not decoration: without it apt reads a package name that
    # starts with `-` as one of its own options. pkg.py has the same rule; this
    # path is the one that used to be missing it.
    cmd = ["apt-get", "install", "-y", "--", pkg]
    if dry_run:
        return "would run: " + " ".join(cmd)
    if shutil.which("apt-get") is None:
        return "apt-get is not available on this system"
    if os.geteuid() != 0:
        return "needs root: sudo " + " ".join(cmd)
    p = subprocess.run(cmd)
    return "done" if p.returncode == 0 else "apt failed with code %d" % p.returncode
