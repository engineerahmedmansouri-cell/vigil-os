#!/usr/bin/env python3
"""Emit the base layer from base.conf: apt sources, pinning, tool route.

  python3 render-base.py           # writes ./dist for the selected BASE
  python3 render-base.py --both    # writes both routes side by side, for review
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "dist")

def conf():
    c = {}
    for line in open(os.path.join(HERE, "base.conf"), encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        c[k.strip()] = v.split(" #")[0].strip().strip('"')
    return c

def own_repo(c):
    if not c["OWN_REPO_URL"]:
        return "# our repo: URL not set yet (OWN_REPO_URL in base.conf)\n"
    return ("deb [signed-by=/usr/share/keyrings/%s-archive-keyring.gpg] %s %s %s\n"
            % (c["OWN_REPO_NAME"], c["OWN_REPO_URL"], c["OWN_REPO_SUITE"], c["OWN_REPO_COMPONENT"]))

def kali(c):
    suite, mirror, comps = c["KALI_SUITE"], c["KALI_MIRROR"], c["KALI_COMPONENTS"]
    src = ("# %s - Kali frozen branch, not kali-rolling\n" % suite
           + "deb %s %s %s\n\n" % (mirror, suite, comps)
           + own_repo(c))
    prefs = ("# hold the whole system to the frozen branch\n"
             "Package: *\nPin: release n=%s\nPin-Priority: 1001\n\n" % suite
             + "# and refuse kali-rolling outright, so nothing can drift back into it\n"
             "Package: *\nPin: release n=kali-rolling\nPin-Priority: -1\n")
    plan = ("base            kali (frozen to %s)\n" % suite
            + "build variant   %s\n" % c["KALI_BUILD_VARIANT"]
            + "tools           %s - Kali packages on the host, one repo only\n" % c["KALI_TOOLS_SOURCE"]
            + "containers      for isolation and the lab, not as a tool source\n"
            + "host repos      Kali only + our signed repo. No Debian, no Arch.\n")
    return src, prefs, plan

def debian(c):
    suite, mirror, comps = c["DEBIAN_SUITE"], c["DEBIAN_MIRROR"], c["DEBIAN_COMPONENTS"]
    sec = c["DEBIAN_SECURITY"]
    src = ("deb %s %s %s\n" % (mirror, suite, comps)
           + "deb %s %s-updates %s\n" % (mirror, suite, comps)
           + "deb %s %s-security %s\n\n" % (sec, suite, comps)
           + own_repo(c))
    host = c["OWN_REPO_URL"].split("//")[-1].split("/")[0] if c["OWN_REPO_URL"] else "repo.vigil-os.local"
    prefs = ("# Debian stable only; nothing from Kali or any rolling branch.\n"
             + "# our packages never outrank Debian's: a conflict must surface, not overwrite.\n"
             + "Package: *\nPin: origin %s\nPin-Priority: 500\n" % host)
    plan = ("base            debian %s (stable)\n" % suite
            + "build variant   %s\n" % c["DEBIAN_BUILD_VARIANT"]
            + "tools           %s - official Kali container image\n" % c["DEBIAN_TOOLS_SOURCE"]
            + "host repos      Debian only + our signed repo. No Kali, no Arch.\n")
    return src, prefs, plan

def emit(c, tag):
    d = DIST if tag == "one" else os.path.join(DIST, tag)
    os.makedirs(d, exist_ok=True)
    route = c["BASE"]
    if route not in ("kali-pinned", "debian-stable"):
        raise SystemExit("BASE must be kali-pinned or debian-stable, got %r" % route)
    src, prefs, plan = kali(c) if route == "kali-pinned" else debian(c)
    open(os.path.join(d, "sources.list"), "w").write(src)
    open(os.path.join(d, "apt-preferences"), "w").write(prefs)
    open(os.path.join(d, "build-plan.txt"), "w").write(plan)
    print("--- %s ---" % route)
    print(plan)
    return d

def main():
    c = conf()
    if "--both" in sys.argv:
        for route in ("kali-pinned", "debian-stable"):
            emit(dict(c, BASE=route), route)
        return
    emit(c, "one")

if __name__ == "__main__":
    main()
