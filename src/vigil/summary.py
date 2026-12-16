"""The one line at the top of the panel, and the only place it is decided.

It summarises measurements, so it must never round a gap up to a pass: a run
with anything unmeasured is not a clean run, however many checks did return
ok. Green means every check measured and none of them found anything.
"""

OK_STATE, WARN, FAIL, UNKNOWN = "ok", "warn", "fail", "unknown"

GREEN = "#2EBE5F"
AMBER = "#FFC53D"
RED = "#E23A39"
GREY = "#8B93A1"


def summarise(results):
    """Return the panel's summary line for a list of check results."""
    total = len(results)
    counts = {}
    for r in results:
        counts[r.get("state", UNKNOWN)] = counts.get(r.get("state", UNKNOWN), 0) + 1

    bad = counts.get(WARN, 0) + counts.get(FAIL, 0)
    unknown = counts.get(UNKNOWN, 0)
    measured = total - unknown

    if total == 0:
        text, colour, clean = "NOTHING MEASURED", GREY, False
    elif bad:
        text, colour, clean = "ACTION RECOMMENDED", (RED if counts.get(FAIL) else AMBER), False
    elif unknown == total:
        text, colour, clean = "NOTHING MEASURED", GREY, False
    elif unknown:
        # Measured and unmeasured together. Not clean, and not green.
        text, colour, clean = "PARTIALLY MEASURED", GREY, False
    else:
        text, colour, clean = "NO ACTION NEEDED", GREEN, True

    parts = ["%d of %d checks measured" % (measured, total)]
    if bad:
        parts.append("%d need attention" % bad)
    if unknown:
        parts.append("%d could not be measured" % unknown)

    return {"text": text, "colour": colour, "clean": clean,
            "measured": measured, "total": total, "bad": bad, "unknown": unknown,
            "sub": " · ".join(parts)}
