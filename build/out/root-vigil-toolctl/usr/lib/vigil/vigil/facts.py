"""The facts the entry is allowed to show.

Every value here is read from this machine at the moment the gate opens, or it
is `unknown` with the reason attached. Nothing on the entry screen is decorative
copy pretending to be a measurement, and nothing is green because it would look
good: the gate is the first place a person learns that this system tells them the
truth about itself.

Read without privileges. That is why the list is short: a firewall ruleset needs
CAP_NET_ADMIN, so the gate leaves it to `vigil checks` after login rather than
printing a state it could not have measured.
"""
import json
import os
import platform
import socket

from . import checks, diag

OK, WARN, FAIL, UNKNOWN = checks.OK, checks.WARN, checks.FAIL, checks.UNKNOWN

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
OS_RELEASE = "/etc/os-release"


def _read(path, limit=4000):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read(limit)
    except OSError:
        return None


def os_release():
    out = {}
    raw = _read(OS_RELEASE)
    for line in (raw or "").splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"')
    return out


def build_string():
    """`DEBIAN 13 TRIXIE / BUILD 0.1`, from the files that decide it."""
    rel = os_release()
    name = (rel.get("NAME") or "Debian").split()[0]
    ver = rel.get("VERSION_ID") or "?"
    code = (rel.get("VERSION_CODENAME") or rel.get("DEBIAN_CODENAME") or "").strip()
    parts = [name, ver] + ([code] if code else [])
    base = " ".join(parts).upper()
    build = rel.get("VIGIL_BUILD") or ""
    return (base + (" / BUILD " + build if build else "")).strip()


def tool_count():
    """How many tools the catalogue carries, counted from the catalogue."""
    raw = _read(os.path.join(DATA, "tools.json"), 4_000_000)
    if raw is None:
        return UNKNOWN, "unknown", "data/tools.json is missing"
    try:
        doc = json.loads(raw)
    except ValueError as exc:
        return UNKNOWN, "unreadable", str(exc)[:80]
    tools = doc.get("tools") or []
    if not tools:
        return UNKNOWN, "empty", "no tools listed in the catalogue"
    return OK, "%d" % len(tools), ""


def host_fact():
    try:
        name = socket.gethostname()
    except OSError as exc:
        return UNKNOWN, "unknown", str(exc)
    return OK, name, ""


def kernel_fact():
    return OK, platform.release(), ""


def _from_check(fn):
    try:
        r = fn()
    except Exception as exc:                     # noqa: BLE001 - shown, never hidden
        return UNKNOWN, "unknown", str(exc)[:120]
    return r.get("state", UNKNOWN), r.get("detail", ""), r.get("reason", "")


def entry_facts():
    """The rows the gate shows: label, value, state, why.

    Four, not ten. The gate is a door, not a dashboard; the panel behind it has
    the full set.
    """
    rows = []

    state, value, why = host_fact()
    rows.append({"id": "host", "label": "HOST", "value": value, "state": state, "why": why})

    state, value, why = kernel_fact()
    rows.append({"id": "kernel", "label": "KERNEL", "value": value, "state": state, "why": why})

    state, value, why = _from_check(checks.check_disk_encryption)
    rows.append({"id": "disk", "label": "DISK", "value": value, "state": state, "why": why})

    state, value, why = tool_count()
    suffix = " in catalogue" if state == OK else ""
    rows.append({"id": "tools", "label": "TOOLS", "value": value + suffix,
                 "state": state, "why": why})
    return rows


def greeting_name(fallback="operator"):
    """A name to put on the door, from the account, not from a guess."""
    try:
        import pwd
        ent = pwd.getpwuid(os.getuid())
        gecos = (ent.pw_gecos or "").split(",")[0].strip()
        return (gecos or ent.pw_name or fallback), ent.pw_name
    except (KeyError, OSError) as exc:
        diag.warn("vigil-facts", "could not read this account's own name", exc)
        return fallback, fallback
