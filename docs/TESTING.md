# VIGIL OS — Testing and validation plan

> **خلاصة بالعربي:** لكل حاجة في VIGIL فيه اختبار بيقول صح ولا غلط، وأهمهم اختبار
> "الصدق": أي فحص مش قادر يقيس لازم يطلع UNKNOWN بسبب مطبوع، وممنوع أي واجهة تعرض
> حالة خضراء لحاجة متقاستش. الاختبارات اللي محتاجة ISO (الإقلاع والتثبيت) لسه
> متعملتش لأن مفيش ISO.

Rule: a component is only "done" when the test that proves it has run and its
output is recorded. Tests that cannot run yet are listed as **not run**, not
skipped silently.

---

## 1. Contract tests — the honesty rule (highest priority)

| # | Test | How | Status |
|---|---|---|---|
| T1 | every check returns a known state | `python3 -m vigil.checks --json` → each `state` in `{ok,warn,fail,unknown}` | passes by construction, no test file yet |
| T2 | `unknown` always carries a reason | assert `reason` non-empty when `state == unknown` | not written |
| T3 | a surface never prints green for `unknown` | run the panel with a stub check that returns `unknown`, assert no `#3DDC84` in the summary | not written |
| T4 | the launcher's availability is `which()` | compare the launcher's READY set with `which` over the catalogue | not written |

T2–T4 are Phase 1 leftovers and the first thing to write in `tests/`. They are
cheap, and they are the tests that stop the product lying.

## 2. Package tests

```bash
# builds
bash build/build-packages.sh

# every package installs, upgrades and removes cleanly in a throwaway root
for d in build/out/repo/pool/main/v/*.deb; do
  dpkg-deb -c "$d" >/dev/null && dpkg-deb -I "$d" >/dev/null || echo "BROKEN $d"
done

# the repository verifies
cd build/out/repo
gpgv --keyring ./vigil-archive-keyring.gpg dists/stable/InRelease
gpgv --keyring ./vigil-archive-keyring.gpg dists/stable/Release.gpg dists/stable/Release
```

Status: builds and signature verification **pass** (run 16 Dec 2026, 02:17).
Install/upgrade/remove in a chroot: **not run** — no root here.

## 3. Surface tests

```bash
# the panel starts, draws, and exits non-zero on a broken check module
Xvfb :99 -screen 0 1100x820x24 &
DISPLAY=:99 python3 -c "import sys; sys.path.insert(0,'src'); from vigil.panel import main; main()"

# the CLI's machine-readable output is stable
python3 src/bin/vigil checks --json | jq -e 'length == 6'

# the launcher agrees with the CLI about what is installed
python3 src/bin/vigil tools list | grep -c '^\s*\*'   # '*' marks installed
```

Status: panel and launcher run under Xvfb and were photographed; a click on a
ready row was exercised (`dig` ran in a terminal, exit 0 recorded). The
`--json` shape test and the agreement test are **not written**.

## 4. ISO tests (Phase 7 — none of these have run)

| # | Test | Pass condition |
|---|---|---|
| I1 | image builds | `build/iso/build-iso.sh` exits 0 and `images/*.iso` exists |
| I2 | checksum published | `sha256sum` of the ISO recorded in `releases/` |
| I3 | boots under UEFI | QEMU with OVMF reaches the desktop |
| I4 | boots under BIOS | QEMU with SeaBIOS reaches the desktop |
| I5 | live session works | panel opens, six checks report, launcher opens a tool |
| I6 | installs with LUKS | Calamares completes, reboot asks for the passphrase, system boots |
| I7 | installs without LUKS | same, and the panel then reports `WARN` on disk encryption — honestly |
| I8 | upgrade path | `apt update && apt full-upgrade` on the installed system leaves it booting |
| I9 | recovery | a documented recovery boot works after a broken upgrade |

Until I1–I9 have run, the ISO is **designed, not built**, and every document says
so. This is the specification's own rule and it is not negotiable.

## 5. What "done" means for a phase

- Phase 1 (this one): documents written, environment inspected, decisions
  recorded, scripts exist. **Done.**
- Phase 2: a Debian trixie image builds and boots in a VM, with the panel
  installed. Not started; blocked on D-001 confirmation.
- Phase 3: tools arrive through our repository with tiers assigned; the launcher
  shows them ready because they are installed, not because they are listed.

---

## 7. Containment — the hog test

The claim under test: **VIGIL keeps working when you open too many heavy tools,
it stops the one that caused the problem, and it tells you why.** It is measured
on a 2 GB machine, because that is where it can fail.

| Step | What happens | Pass condition |
|---|---|---|
| 1 | `vigil-hogtest` sees the flag disk (or `vigil.hogtest=1`) and prints `--- trigger: disk` | the line exists in `serial.log`; otherwise the verdict step fails the run |
| 2 | a 3 GB hog starts through `/usr/local/bin/vigil-guard` with a 45% ceiling | the hog is gone within 300 s |
| 3 | the guard writes a record | `$XDG_RUNTIME_DIR/vigil-kills.jsonl` has a line whose `tool` is `vigil-hog` |
| 4 | the session is still usable | `xfce4-terminal --disable-server` opens and writes `/tmp/vigil-terminal-alive` |
| 5 | the test says so | `HOGTEST PASS` on the serial line, and `=== end hogtest` before QEMU is stopped |

What this test does **not** prove: that the ceiling behaves the same on real
hardware, on 16 GB, or under a real workload. It proves the mechanism fires once,
on one machine, under emulation.

Status: **written, never run.** Nothing in the containment set has been built
into an image.

Unit-level tests that do run, on any machine:

```bash
python3 -m unittest discover -s tests      # 42 tests, no root, no systemd
```

`tests/test_guard.py` runs the real guard with `systemd-run` and `systemctl`
stubbed: it proves the guard asks for the ceilings and the `CollectMode` that
keeps a failed unit readable, records an `oom-kill`, records a signal death
without calling it an OOM kill, and refuses a command that is not a plain binary
name. It does not prove the kernel kills.
