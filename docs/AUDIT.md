# AUDIT — the master prompt's rules, checked against the build

ملخص بالعربي: ده تدقيق بند بند على القواعد الإلزامية اللي في القسم 10 من البرومبت الرئيسي،
على البناء اللي موجود دلوقتي. كل بند ليه حالة واحدة من تلاتة: **متحقق**، **مش متحقق**،
أو **مش ممكن نتحقق منه لسه**، ومعاه الدليل. مفيش بند متحقق من غير دليل في الملف ده.

The prompt is a working rulebook, not an artifact the distro ships. Its rules are applied to
the work and audited here. Audit run: 16 Dec 2026, 04:29, against the tree at
`/downloads/distro-kit` and the packages built at 04:27.

Legend: **MET** = met, with evidence. **NOT MET** = not met, with what is missing.
**CANNOT VERIFY** = needs a machine or a step this build box cannot do.

| # | Rule (verbatim from the prompt, §10) | State | Evidence |
|---|---|---|---|
| 1 | Do not pretend that a feature is implemented when it is only designed. | MET | `BUILD-STATUS.md` §1 vs §2 split real from designed; `HANDOVER.md` §1 vs §2 the same; `docs/ARCHITECTURE.md` carries a status per application; the panel prints `UNKNOWN` rather than a guess (`src/vigil/checks.py`). |
| 2 | Do not create fake dashboards with fabricated system information. | MET, after a correction in this audit | Every panel number comes from `checks.py`, which returns `ok | warn | fail | unknown` plus a reason string. **Correction, 16 Dec 05:00: this rule was reported MET at 04:29 and that was wrong.** `panel.py` decided the summary inline: anything that was not warn or fail fell through to a green `NO ACTION NEEDED`, so a run of three measured checks and three unmeasured ones printed a clean machine. A summary that turns unmeasured into clean is a fabricated dashboard in the one place it matters. Fixed at `44e6934`: the decision lives in `src/vigil/summary.py`, a mixed run reports `PARTIALLY MEASURED` in grey, green is reserved for a run where every check measured and none warned, and `tests/test_summary.py` pins it with six cases including one ok plus one unknown. The earlier MET overstated the build and is recorded here as such. |
| 3 | Do not leave critical functionality as placeholder buttons. | MET | 7 buttons in the source, 7 `clicked` handlers (counted across `src/vigil/*.py`). A tool that is not installed renders no button at all, only a greyed `NOT INSTALLED` row with a tooltip naming the missing package. |
| 4 | Do not overwrite or modify the host operating system without explicit permission. | MET | Nothing in the kit writes outside its own tree. `build/iso/minimal/build-minimal.sh` refuses to run without root and has a `--check` mode that only validates inputs. `build/iso/build-iso.sh` refuses at the first root check. |
| 5 | Do not execute destructive disk operations automatically. | MET | No `dd`, `mkfs`, `parted`, `sgdisk`, `wipefs`, `shred` or `fdisk` anywhere in the scripts or the Python (searched the whole tree). Image writing is left to `live-build` and is not run here at all. |
| 6 | Do not install unverified packages. | MET | Our repo is signed and the key is pinned: `build/sign-repo.sh` verifies with `gpgv` on every build (last: 04:27:37, Good signature). The image hook installs through `apt` with `signed-by=/etc/apt/keyrings/vigil-archive.gpg`, and the sources list is Debian plus our own repo only. The three out-of-Debian extras are scripts that nothing calls automatically. |
| 7 | Do not weaken host security to make tools work. | MET | The launcher runs tools as the user: no `sudo`, no `pkexec` in any code path (`src/vigil/launcher.py`). `sudo` appears only as text printed for the user to run themselves (`src/vigil/panel.py` fix lines, `src/vigil/toolctl.py`). A setuid binary triggers a confirmation dialog before it runs. Nothing disables AppArmor, the firewall or Secure Boot. |
| 8 | Do not silently ignore errors. | MET, after a fix in this audit | Found: four `|| true` in the image install hook, which is exactly a silent ignore. Fixed at 04:29: each step now goes through a `run()` wrapper, failures are collected and printed as "THESE STEPS FAILED WHILE BUILDING THIS IMAGE" with the image still produced. The one legitimate optional copy (`helpers.rc`) now tests for the file and says so when it is absent. |
| 9 | Do not compromise the Debian base for convenience. | MET | Base is Debian 13 trixie (`base/base.conf`, `docs/DECISIONS.md` D-001); the Kali route is documented as rejected, not deleted; no foreign repository is added; our packages are pinned at 500 so they never outrank Debian's. |
| 10 | Write maintainable and documented code. | MET | Every module carries a docstring stating its rule (e.g. `launcher.py` on never showing a tool as working when it is not); `docs/` holds ARCHITECTURE, DECISIONS, BASE, DESKTOP, TESTING, UPDATE-DISCIPLINE, TOOL-DOCS, VISUAL-REFERENCE. Caveat: there is no test suite, which is rule 11, not this one. |
| 11 | Test every important component. | NOT MET, closer | A suite now exists: `tests/` runs 17 unittest cases covering the measurement contract (`checks.py` returns only the four states, UNKNOWN always carries a reason, ids unique, system_info complete), the catalogue (fields the UI draws, unique names, every tier has its basis, every category declared) and the package layer (apt's simulation parsed correctly, an unknown action refused, no change without a terminal to confirm on). Still not met for the whole system: the panel, launcher, first-run screen and the image build have no automated tests, only captures. |
| 12 | Prefer secure, established implementations over reinventing security-critical components. | MET | Uses `gpgv`, `dpkg`/`apt` with signed-by, GTK3 via `python3-gi`, `live-build`/`debootstrap` for the image. No hand-rolled cryptography, no custom package verification, no custom update mechanism. |

## The tool list

The prompt's tool list is superseded by `docs/MASTER-PROMPT-TOOLS.md`, and the catalogue
that ships (`src/vigil/data/tools.json`) is built from that list: 96 tools in 10 sections,
each with a package, a tier and a recorded basis for the tier. Applied, not restated.

## Two rules the audit did not overturn

Per the founder's instruction, these rules do not cancel judgement or earlier agreements:
the Debian base decision stands, the three out-of-Debian components stay as labelled
optional scripts, and nothing in this audit was allowed to change a decision that was
already agreed. The one change made was to a real defect (rule 8), not to a decision.

## What this audit cannot say

- Rule 4 and rule 6 are verified for the scripts as written, not for an image, because no
  image has ever been built here.
- Rule 11 needs work that has not started.
- Nothing here proves the system is secure. It proves the build does not claim more than
  it can show.
