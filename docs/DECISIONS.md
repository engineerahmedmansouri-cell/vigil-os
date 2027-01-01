# VIGIL OS — Technical decisions

> **خلاصة بالعربي:** كل قرار هنا مكتوب بالسبب والبدائل اللي اترفضت. أهم قرار ولسه
> محتاج تأكيدك في سطر واحد: الأساس بقى **Debian 13 (trixie)** حسب البرومبت بتاعك،
> وده بيلغي قرار قديم كان **Kali متجمّد على last-snapshot**. مفيش حاجة اتغيرت في الملفات
> لحد ما تأكد.

Format: one decision per section, with the reason, what was rejected and why, and
what it costs. A decision marked **open** is not settled and nothing downstream
should be built on it.

---

## D-001 — Foundation: Debian 13 "trixie" (stable) — **RESOLVED 16 Dec 2026**

**Decision as specified:** the operating-system foundation is Debian Stable.
Today that is **Debian 13, codenamed trixie**, latest point release **13.8**
(21 November 2026), per debian.org/releases.

**Why:** the specification says it twice — "Use Debian Stable as the primary
operating-system foundation" (§1) and "Do not compromise the Debian base for
convenience" (§10). A stable base is the only way "stability is a core
requirement" (§6) can be true.

**What this supersedes:** an earlier decision in this project fixed the base to
**Kali frozen on `kali-last-snapshot` with a `-1001` pin on kali-rolling**. The
artefacts built so far (`base/dist/kali-pinned/sources.list`,
`apt-preferences`, `build-plan.txt`) come from that decision and still exist.

**Why the two disagree, in plain terms:** Kali is built on Debian *testing*
(kali.org/docs/policy/kali-linux-relationship-with-debian), so a Kali base is a
testing base with security tools on top. Debian Stable is the opposite trade:
older packages, far fewer surprises. The specification asks for the second.

**Resolved 16 December 2026.** Ahmed's master prompt (2:35am) is the newer
instruction and it names Debian Stable twice, in §1 and §10; it supersedes the
earlier Kali-pinned decision. `base/base.conf` now reads `BASE="debian-stable"`
and `base/dist/debian-stable/` holds the rendered sources and pin.

**The Kali route is kept, not deleted.** `base/dist/kali-pinned/` still holds the
frozen `kali-last-snapshot` sources and the `-1001` / `-1` pins, and
`render-base.py --both` regenerates both routes. It stays in the tree as the
rejected option, for one reason worth remembering: a Kali base is a Debian
testing base with tools on top, so it trades the stability §6 demands for newer
packages. It is also the only route that lets Kali packages install directly,
which is exactly what D-002 forbids.

**Cost of the decision:** the Kali repository cannot be used as a tool source
(D-002), so every tool outside Debian must be rebuilt or containerised. That is
the price of a stable base, and it is the price the specification chose.

---

## D-002 — No repository mixing, ever

**Decision:** the finished system's `sources.list` contains Debian trixie, trixie
security, and the VIGIL repository. Nothing else. Kali, Parrot, Arch and Debian
testing never appear there.

**Why:** the specification forbids it (§1, §6) and it is the single most common
way a "stable" distribution stops being stable: one Kali package pulls a testing
libc and the base is gone.

**Rejected:** adding Kali's repository and pinning it low. Rejected because a pin
is a promise about every future dependency, and the first exception breaks it
silently. Rejected: using `kali-last-snapshot` as a repository, same reason.

**Cost:** tools arrive later than a `apt install` would.

---

## D-003 — Three tiers for tools

**Decision:** every catalogue entry belongs to exactly one tier.
- **Tier 1, rebuilt:** source from Kali/Parrot, built against trixie, published
  into our repository with our signature.
- **Tier 2, repackaged:** architecture-independent things (scripts, wordlists,
  Python tools) that do not bind to a suite.
- **Tier 3, container:** anything that needs Arch or Kali rolling; runs in an
  isolated container image, never on the host package manager.

**Why:** it keeps D-002 true while still giving access to the tooling people
actually want.

**Status:** the tier is a field on each catalogue entry. Not yet populated —
`src/vigil/data/tools.json` has name, category, package, command, description,
and no tier. Adding it is a Phase 3 task.

---

## D-004 — Our own signed repository

**Decision:** VIGIL ships its own apt repository, signed with a dedicated key,
`InRelease` plus `Release.gpg`, and the public key installed at
`/etc/apt/trusted.gpg.d/`.

**Why:** without it, VIGIL packages would have to be installed by hand and
nothing could be verified; with it, `apt` verifies every package and every index.

**Status: built.** Key `592CFD44D10096ADEBC33CEF71C9A79D6E7FA67D`,
`VIGIL Archive <archive@vigil.local>`; three packages; `gpgv` returns
`Good signature` on both files. The private key is deliberately not in the kit.

---

## D-005 — XFCE as the desktop

**Decision:** XFCE, not KDE Plasma.

**Why:** the panel and the launcher are GTK3, so they are native on XFCE and
foreign on Plasma; XFCE's memory floor lets the machine spend its RAM on tools
and VMs instead of the shell; and the specification allows either, "selected
according to hardware requirements and stability" (§2A).

**Rejected:** KDE — heavier, and our GTK surfaces would look bolted on.
**Rejected:** a custom compositor or shell — years of work for no security gain.

---

## D-006 — Python 3 + GTK3 for every VIGIL surface

**Decision:** all first-party GUI code is Python 3 with PyGObject/GTK3; the CLI
is Python 3 with no third-party dependencies.

**Why:** Debian ships `python3-gi` and `gir1.2-gtk-3.0` in main, so the
dependency chain is base packages, not vendored code; the panel already runs this
way; and a security tool that cannot be read by its user is a liability.

**Rejected:** Electron (hundreds of MB, a browser engine in a security OS),
Qt (fine, but then XFCE+GTK and Qt both ship), Go/Rust GUIs (better binaries,
much slower to iterate at this stage).

**Cost:** Python startup is slower than a compiled binary; acceptable for
surfaces that open on demand.

---

## D-007 — The measurement contract is a hard rule, not a style

**Decision:** every security state shown anywhere in VIGIL comes from
`src/vigil/checks.py`, which returns `ok | warn | fail | unknown` plus a reason
string, plus the time it was measured. A surface may not compute its own idea of
"fine".

**Why:** the specification's tenth rule forbids fabricated dashboard values and
placeholder buttons. A contract with a mandatory reason field makes the honest
answer the easy one.

**Consequence:** adding a check means adding it once, in `checks.py`, and it
appears everywhere. There is no second implementation to drift.

---

## D-008 — The launcher runs tools as the user, never as root

**Decision:** a ready row runs the binary in a visible terminal, as the invoking
user. No `sudo`, no `pkexec`, no hidden shell. A setuid binary triggers an
explicit confirmation first. A missing tool is not clickable and its tooltip says
which package is missing.

**Why:** the specification forbids executing with elevated privilege without
explicit authorisation (§4, §10), and a launcher that silently escalates is how
people learn to click through prompts.

**Status: built and exercised** — a click on `dig` opened a terminal, ran it, and
printed the exit status; the launcher footer recorded `started dig in
xfce4-terminal`.

---

## D-009 — The ISO is built on a machine with root, and the scripts say so

**Decision:** `build/iso/build-iso.sh` performs preflight checks and refuses to
run without root, `live-build`, `debootstrap`, a network and enough disk. It
never pretends.

**Why:** the build environment inspected in Phase 1 has none of those (see
ARCHITECTURE §7). A script that fails loudly is honest; a script that half-runs
and exits zero is how an ISO gets announced that does not exist.

**Status:** executed. The ISO is built on every push to main, published as a split release, booted under UEFI and BIOS, installed to a disk and recorded. `docs/TESTING.md` §4 says which of the ISO tests have run.

---

## D-010 — Brand: two sizes, one colour

**Decision:** two marks. Full detail at 32px and above; a simplified two-point
crest at 16 and 24. The eye is the only colour (`#FF6A00`) anywhere in the
system. Teeth are solid, not cut-outs.

**Why:** at 16–24px the detailed jaw turns to mud; at 32px and above the
simplified mark looks unfinished. Ahmed approved both rules explicitly.

**Status: built.** `brand/mark/` holds every size, the silhouettes, the SVGs and
`NOTE.md`; `brand/dist/` holds what ships.

---

## D-011 — Documents in English, with an Arabic summary on top

**Decision:** engineering documents are English with a short Egyptian-Arabic
summary at the top of each file.

**Why:** they have to survive being handed to another engineer (Ahmed asked for
exactly that), and English is what the toolchain, the specification and any
future contributor read. The summary keeps them usable to him tonight.

**Cost:** two audiences to keep in step; the summary is deliberately short so it
cannot drift far.

---

## D-012 — Containment: one launch path, a ceiling per tool, one OOM guard

**Decision:** every tool the panel or the launcher starts goes through
`/usr/local/bin/vigil-guard`, which runs it inside a `systemd-run --user --scope`
unit with `MemoryHigh=60%`, `MemoryMax=75%` and `MemorySwapMax=0` of this
machine's RAM. `/usr/bin/vigil-run` is a shim that execs the guard, so no caller
can start a tool outside it. zram gives half the RAM as compressed swap, and
**systemd-oomd is the only OOM killer installed**. A scope that dies with
`Result=oom-kill` writes one JSON line (tool, time, reason, peak) to
`$XDG_RUNTIME_DIR/vigil-kills.jsonl` and prints a sentence where the tool ran;
the panel shows the newest line and nothing when there is none.

**Why a scope and not a prediction:** a launcher cannot know which tool will
misbehave. Enforcement does not need to. The ceilings are percentages, so the
same image behaves sensibly on 2 GB and on 16 GB.

**Why oomd and not earlyoom:** two killers racing produce kills nobody can
explain, and the whole point of this work is that a kill has a name. systemd-oomd
acts on cgroups at a memory-pressure threshold, so the unit it kills is a whole
tool and the kill is attributable through that unit's `Result`. earlyoom picks a
single process by RSS, which can take the terminal or the session's own shell
instead of the tool, and leaves nothing to attribute afterwards. If oomd is ever
replaced, earlyoom must not be added alongside it.

**Why swap is capped at zero for a tool:** with zram underneath, a runaway tool
that can push the machine into compressed swap is exactly how a session stops
answering while nothing appears to be at fault.

**Status: built, not measured.** The scripts, the drop-ins and the packages are
in the tree; nothing in this decision has been run on a booted image yet. What
proves it is D-013's test.

---

## D-013 — The hog test is the product, and it is asked for with a disk

**Decision:** every boot test starts a 3 GB memory hog through the real launch
path on a 2 GB machine and passes only if (a) the tool was stopped and a record
naming it exists, and (b) a new terminal still opens and writes a file
afterwards. The test is asked for by attaching a 16-byte disk whose first bytes
read `VIGIL-HOGTEST-1`; `vigil.hogtest=1` on the kernel command line still works
for a person testing by hand.

**Why a disk and not typing at the boot menu:** the first version TABbed at the
isolinux menu and typed the parameter. That depends on a keysym the menu accepts
and on the menu still being open, and both were unverifiable without a boot.
When either fails the test does not run and the run goes green having measured
nothing, which is worse than no test. A disk is attached or it is not, the guest
reports which trigger it saw, and the verdict step fails loudly when the test
never started or never finished.

**Status: written, never run.** No image containing it has been built.

---

## Open questions, in the order they block work

1. ~~D-001 — Debian or Kali base.~~ **Resolved 16 Dec 2026: Debian 13 trixie.**
2. ~~Tool tier assignment (D-003) for the 74 catalogue entries.~~ **Done 16 Dec
   2026: 50 / 4 / 19 / 1 across tiers 0–3.** What is not done is acting on the
   tiers: nothing has been rebuilt or repackaged yet.
3. Whether the Security Center grows inside `panel.py` or becomes its own
   process. Decide when the AppArmor and Secure Boot checks land.
4. The VIGIL repository URL (`OWN_REPO_URL` in `base/base.conf`) is still unset,
   so the sources line ships commented out. It needs a real host before the
   first image.
