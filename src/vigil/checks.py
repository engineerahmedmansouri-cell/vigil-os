"""The six checks.

Every check measures the machine it is running on, right now. A check that
cannot measure returns `unknown` with the reason - it never guesses, and it
never reports a protection it has not observed.
"""
import os
import shutil
import signal
import subprocess
import time

OK, WARN, FAIL, UNKNOWN, NA = "ok", "warn", "fail", "unknown", "na"


def _run(cmd, timeout=8):
    """Run a command with a deadline that actually ends it.

    subprocess.run(timeout=) kills the direct child and then waits for its pipes
    to close. apt-get starts /usr/lib/apt/methods/* helpers that inherit those
    pipes, and on a machine with a network they can hold them open, so a call
    that was supposed to give up after 25 s never returned at all: on
    iso-20261229-2114 booted with a NIC, `vigil checks` sat there and the bar's
    WATCH readout stopped updating (the faulthandler dump in bar.log has the
    checks thread inside subprocess.communicate). The child gets its own
    session now, and the whole group is killed when the deadline passes.
    """
    cmd = [_path(cmd[0])] + list(cmd[1:])
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             stdin=subprocess.DEVNULL, text=True,
                             start_new_session=True)
    except FileNotFoundError:
        return 127, "", "not installed"
    except Exception as exc:                      # noqa: BLE001 - reported, not hidden
        return 1, "", str(exc)
    try:
        out, err = p.communicate(timeout=timeout)
        return p.returncode, (out or "").strip(), (err or "").strip()
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except OSError:
            p.kill()
        try:
            p.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        return 124, "", "timed out after %ss" % timeout


# The session's PATH is the user's PATH, and a live session's user does not get
# /usr/sbin: nft, iptables and friends live there. iso-20261230-0207 had nftables
# installed and the firewall check still said "nftables tooling is not installed",
# because which() only looks at PATH. These are the directories an administrator's
# tools live in; looking there is not a guess about where a binary is, it is the
# FHS.
SBIN_DIRS = ("/usr/local/sbin", "/usr/sbin", "/sbin")


def _path(name):
    """The binary's path, from PATH or from the sbin directories."""
    found = shutil.which(name)
    if found:
        return found
    for d in SBIN_DIRS:
        candidate = os.path.join(d, name)
        if os.access(candidate, os.X_OK):
            return candidate
    return name


def _have(name):
    return os.path.isabs(_path(name)) or shutil.which(name) is not None


def _result(cid, title, state, detail, reason=""):
    return {
        "id": cid,
        "title": title,
        "state": state,
        "detail": detail,
        "reason": reason,
        "measured_at": time.strftime("%H:%M:%S"),
    }


def _is_live_session():
    """Is this the live medium rather than an installed system?

    boot=live on the kernel command line is what live-boot itself keys on, and
    live-boot writes /run/live. Either one is enough; both are checked because a
    session that lost one of them should still be recognised as live.
    """
    try:
        with open("/proc/cmdline", encoding="utf-8", errors="replace") as fh:
            if "boot=live" in fh.read():
                return True
    except OSError:
        pass
    return os.path.isdir("/run/live")


def check_disk_encryption():
    cid, title = "disk", "Disk encryption"
    if not _have("lsblk"):
        return _result(cid, title, UNKNOWN, "lsblk is not installed",
                       "cannot read block devices without lsblk")
    rc, out, err = _run(["lsblk", "-o", "NAME,TYPE,FSTYPE", "-n", "-l"])
    if rc != 0:
        return _result(cid, title, UNKNOWN, "lsblk failed", err[:200] or "no output")
    crypts = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "crypt":
            crypts.append(parts[0])
    if crypts:
        return _result(cid, title, OK, "LUKS on " + ", ".join(crypts[:3]),
                       "encrypted block device is present and mapped")
    # A live session has no disk of its own to encrypt: the storage is the boot
    # medium. Warning about that every boot trains the reader to ignore the one
    # readout that is supposed to mean something, so on a live session this is
    # "not applicable" - neutral, not a pass and not a warning. Installed on a
    # disk, the same finding is a real warning.
    if _is_live_session():
        return _result(cid, title, NA,
                       "not applicable: this is a live session, not an installed disk",
                       "the running system boots from the medium; encryption is a question "
                       "for the installed system")
    return _result(cid, title, WARN, "no encrypted block device is mounted",
                   "the running system's storage is not encrypted")


# The live ruleset needs CAP_NET_ADMIN to read, which an ordinary session does
# not have. The image writes a copy of it at boot (vigil-firewall-snapshot), and
# the check reads that copy: the rules themselves, not "a service is running",
# which would be a claim nobody measured. /run is a tmpfs, so a snapshot can
# only be from this boot.
SNAPSHOT = "/run/vigil/firewall.ruleset"
SNAPSHOT_AT = "/run/vigil/firewall.snapshot-at"


def _firewall_snapshot():
    try:
        with open(SNAPSHOT, encoding="utf-8", errors="replace") as fh:
            rules = fh.read()
    except OSError:
        return None, None
    try:
        with open(SNAPSHOT_AT, encoding="utf-8") as fh:
            when = fh.read().strip()
    except OSError:
        when = "unknown time"
    return rules, when


def check_firewall():
    cid, title = "firewall", "Firewall"
    if not _have("nft"):
        return _result(cid, title, UNKNOWN,
                       "nft is not installed (looked in PATH, /usr/sbin, /sbin)",
                       "no nft binary, so the ruleset cannot be read")
    rc, out, err = _run(["nft", "list", "ruleset"])
    taken = ""
    if rc != 0:
        low = err.lower()
        if "permission" not in low and "operation not permitted" not in low:
            return _result(cid, title, UNKNOWN, "nft failed", err[:200] or "no output")
        out, when = _firewall_snapshot()
        if out is None:
            return _result(cid, title, UNKNOWN, "ruleset needs root to read",
                           "nft list ruleset requires CAP_NET_ADMIN, and no snapshot "
                           "from this boot is readable at %s" % SNAPSHOT)
        taken = " (snapshot taken %s)" % when
    rules = [l for l in out.splitlines() if l.strip() and not l.strip().startswith("#")]
    if not rules:
        return _result(cid, title, WARN, "nftables is present but the ruleset is empty" + taken,
                       "an empty ruleset filters nothing")
    return _result(cid, title, OK, "%d rule lines loaded%s" % (len(rules), taken), "")


def check_tor():
    cid, title = "tor", "Tor routing"
    if _have("systemctl"):
        rc, out, _ = _run(["systemctl", "is-active", "tor"])
        state = out.splitlines()[0] if out else ""
        if state == "active":
            return _result(cid, title, OK, "tor service is active", "")
        if state in ("inactive", "failed", "unknown"):
            return _result(cid, title, WARN, "tor service is %s" % state,
                           "traffic is not routed through Tor")
    rc, out, _ = _run(["pgrep", "-x", "tor"]) if _have("pgrep") else (1, "", "")
    if rc == 0 and out:
        return _result(cid, title, OK, "tor process running (pid %s)" % out.split()[0],
                       "no service manager, measured the process directly")
    if not _have("systemctl") and not _have("pgrep"):
        return _result(cid, title, UNKNOWN, "no way to observe tor",
                       "neither systemctl nor pgrep is available")
    return _result(cid, title, WARN, "tor is not running", "traffic leaves the machine directly")


def _default_iface():
    rc, out, _ = _run(["ip", "route", "show", "default"])
    if rc == 0 and out:
        parts = out.split()
        if "dev" in parts:
            return parts[parts.index("dev") + 1]
    for iface in os.listdir("/sys/class/net") if os.path.isdir("/sys/class/net") else []:
        if iface != "lo":
            return iface
    return None


def check_mac():
    cid, title = "mac", "MAC address"
    iface = _default_iface()
    if not iface:
        return _result(cid, title, UNKNOWN, "no network interface found",
                       "cannot read a MAC without an interface")
    try:
        with open("/sys/class/net/%s/address" % iface) as fh:
            current = fh.read().strip()
    except OSError as exc:
        return _result(cid, title, UNKNOWN, "cannot read %s" % iface, str(exc))
    try:
        with open("/sys/class/net/%s/perm_addr" % iface) as fh:
            permanent = fh.read().strip()
    except OSError:
        return _result(cid, title, UNKNOWN, "%s is %s" % (iface, current),
                       "driver exposes no permanent address, so randomisation cannot be confirmed")
    if not permanent or permanent == "00:00:00:00:00:00":
        return _result(cid, title, UNKNOWN, "%s is %s" % (iface, current),
                       "permanent address is not reported by this driver")
    if current.lower() != permanent.lower():
        return _result(cid, title, OK, "%s is randomised (%s, hardware %s)" % (iface, current, permanent), "")
    return _result(cid, title, WARN, "%s is the hardware address (%s)" % (iface, current),
                   "not randomised; the same MAC identifies this machine on every network")


def check_ports():
    cid, title = "ports", "Listening ports"
    if not _have("ss"):
        return _result(cid, title, UNKNOWN, "ss is not installed", "cannot list listening sockets")
    rc, out, err = _run(["ss", "-tuln"])
    if rc != 0:
        return _result(cid, title, UNKNOWN, "ss failed", err[:200] or "no output")
    exposed, local = [], []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 5:
            continue
        addr = parts[4]
        host = addr.rsplit(":", 1)[0]
        if host in ("0.0.0.0", "[::]", "*", "[::*]"):
            exposed.append(addr)
        else:
            local.append(addr)
    if exposed:
        return _result(cid, title, WARN, "%d listening on all interfaces: %s"
                       % (len(exposed), ", ".join(exposed[:4])),
                       "reachable from the network, not just this machine")
    if local:
        return _result(cid, title, OK, "%d listening, loopback only" % len(local), "")
    return _result(cid, title, OK, "nothing is listening", "")


def check_updates():
    cid, title = "updates", "Security updates"
    if not _have("apt-get"):
        return _result(cid, title, UNKNOWN, "apt is not present", "this is not an apt system")
    lists = "/var/lib/apt/lists"
    if not os.path.isdir(lists) or not os.listdir(lists):
        return _result(cid, title, UNKNOWN, "no package lists on disk",
                       "apt has never updated here, so nothing can be compared")
    rc, out, err = _run(["apt-get", "-s", "-o", "Debug::NoLocking=1", "upgrade"], timeout=25)
    if rc != 0:
        return _result(cid, title, UNKNOWN, "apt-get simulate failed", err[:200] or "no output")
    pending = [l for l in out.splitlines() if l.startswith("Inst ")]
    stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(lists)))
    if pending:
        return _result(cid, title, WARN, "%d upgrades available (lists %s)" % (len(pending), stamp), "")
    return _result(cid, title, OK, "up to date (lists %s)" % stamp, "")


CHECKS = [check_disk_encryption, check_firewall, check_tor,
          check_mac, check_ports, check_updates]


def run_all():
    return [fn() for fn in CHECKS]


def system_info():
    info = {"hostname": os.uname().nodename, "kernel": os.uname().release,
            "user": os.environ.get("USER") or os.environ.get("LOGNAME") or "?"}
    name = "unknown"
    for path in ("/etc/os-release", "/usr/lib/os-release"):
        if os.path.exists(path):
            for line in open(path):
                if line.startswith("PRETTY_NAME="):
                    name = line.split("=", 1)[1].strip().strip('"')
                    break
            break
    info["os"] = name
    try:
        with open("/proc/uptime") as fh:
            up = int(float(fh.read().split()[0]))
        info["uptime"] = "%dh %02dm" % (up // 3600, (up % 3600) // 60)
    except OSError:
        info["uptime"] = "unknown"
    return info
