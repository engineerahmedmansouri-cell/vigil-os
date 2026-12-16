"""What VIGIL stopped, and why.

A tool that dies under a memory ceiling must not leave the person in front of the
screen guessing. The guard (/usr/local/bin/vigil-guard) writes one JSON line per
stop; the panel reads the newest one and says it in words.

The record is deliberately tiny and deliberately boring: tool, when, why, and
what it was using when it was stopped.
"""
import json
import os

RECORD_NAME = "vigil-kills.jsonl"


def record_path():
    base = os.environ.get("XDG_RUNTIME_DIR") or "/run/user/%d" % os.getuid()
    return os.path.join(base, RECORD_NAME)


def last_kill():
    """The newest stop record, or None. Never raises: a missing or damaged file
    is the same as no record, and the panel says nothing rather than something
    wrong."""
    try:
        with open(record_path(), encoding="utf-8") as fh:
            lines = [ln for ln in fh if ln.strip()]
    except OSError:
        return None
    if not lines:
        return None
    try:
        rec = json.loads(lines[-1])
    except ValueError:
        return None
    if not isinstance(rec, dict) or "tool" not in rec:
        return None
    return rec


def human_size(n):
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "unknown"
    if n >= 1024 ** 3:
        return "%.1f GB" % (n / 1024 ** 3)
    if n >= 1024 ** 2:
        return "%.0f MB" % (n / 1024 ** 2)
    if n > 0:
        return "%.0f KB" % (n / 1024)
    return "unknown"


def describe(rec):
    """One line, in the words the bar uses."""
    if not rec:
        return None
    when = (rec.get("ts") or "")[11:16]
    tool = rec.get("tool") or "a tool"
    peak = human_size(rec.get("peak_bytes"))
    limit = rec.get("limit") or "its limit"
    reason = rec.get("reason") or ""
    if reason == "oom-kill":
        what = "it ran out of its %s memory ceiling" % limit
    elif reason == "timeout":
        what = "it was stopped after running too long"
    else:
        what = "it was stopped (%s)" % reason if reason else "it was stopped"
    if when:
        return "%s at %s — %s (peak %s)." % (tool, when, what, peak)
    return "%s — %s (peak %s)." % (tool, what, peak)
