# VIGIL OS — Architecture

> **خلاصة بالعربي:** VIGIL OS مبني على Debian 13 (trixie) كأساس ثابت، وفوقه طبقة أدوات
> بتدخل من مستودعنا الموقّع بس — مفيش خلط مستودعات. كل حاجة ليها حالة واضحة:
> **مبني** (شغال ومتجرّب)، **جزئي**، أو **تصميم بس**. الملف ده بيقول الحقيقة لكل جزء،
> ومكتوب بالإنجليزي عشان تقدر تسلمه لمهندس.

Status of this document: Phase 1 deliverable, written 16 December 2026.
Every component carries one of three labels: **Built** (runs, and was run),
**Partial** (runs, with named gaps), **Designed** (written down, not built).

---

## 1. What VIGIL OS is

A Debian-based operating system for security engineering, with its own identity,
its own signed package repository, and a rule that no surface may claim a state
it did not measure.

It is not a Kali clone and not a themed Debian. The parts that make it VIGIL:

| Part | What it is | Status |
|---|---|---|
| Security panel | six measured checks, honest UNKNOWN | Built |
| Toolkit launcher | categorised tool menu behind the mark | Built |
| `vigil` CLI | status, checks, tools list/search/info | Built |
| Signed repository | our own `vigil-brand/toolctl/panel` packages | Built |
| Brand | dragon mark, two sizes, terminal palette | Built |
| Desktop theme | XFCE theme, wallpapers, icons | Designed |
| Security Center (full) | the panel extended to AppArmor, Secure Boot, updates | Partial |
| Tool Manager (install/remove/rollback) | GUI over apt with signatures and rollback | Designed |
| System Guardian | FIM, service watch, hardening reports | Designed |
| Lab Manager | KVM/QEMU labs with snapshots | Designed |
| AI Assistant | local inference, no data leaving the machine | Designed |
| ISO | bootable, UEFI, LUKS, Calamares | Designed (script written, never run) |

The honest reading of that table: **three of the twelve parts run today**, one is
half there, and eight are paper. The paper parts have documents and, where
possible, scripts — not buttons.

---

## 2. Layering

```
┌──────────────────────────────────────────────────────────────┐
│ surfaces      panel (GTK)   launcher (GTK)   vigil (CLI)     │  Built
├──────────────────────────────────────────────────────────────┤
│ measurement   src/vigil/checks.py — six checks, each returns │  Built
│               ok / warn / fail / unknown + the reason string │
├──────────────────────────────────────────────────────────────┤
│ tool layer    catalogue (tools.json) + which() availability  │  Built
│               install/remove via apt                          │  Designed
├──────────────────────────────────────────────────────────────┤
│ packages      vigil-brand, vigil-toolctl, vigil-panel         │  Built
│               signed repo, key 592CFD44…                      │  Built
├──────────────────────────────────────────────────────────────┤
│ base          Debian 13 trixie (13.8), pinned, no mixing     │  Designed
└──────────────────────────────────────────────────────────────┘
```

The rule that holds the layers together: **surfaces never invent state.** The
panel and the launcher both ask a lower layer and print what came back. If a
check cannot measure, it returns `unknown` with a reason string, and the surface
must show that string. There is no default-true anywhere in the path.

---

## 3. How a tool gets into VIGIL

The specification forbids mixing Debian Stable, Debian Testing, Kali Rolling and
Arch in one package manager. That single rule drives the whole tool strategy.

```
                  ┌─────────────────────────────────────────┐
   Debian 13      │ apt: deb.debian.org (trixie, main)      │  foundation
   trixie         │ security.debian.org (trixie-security)   │
                  └─────────────────────────────────────────┘
                  ┌─────────────────────────────────────────┐
   VIGIL          │ apt: our signed repo, dists/stable      │  our packages
   repository     │ key 592CFD44…, InRelease + Release.gpg  │
                  └─────────────────────────────────────────┘
                  ┌─────────────────────────────────────────┐
   rebuilt        │ source from Kali/Parrot, rebuilt against│  curated tools
   tools          │ trixie, published into our repository   │
                  └─────────────────────────────────────────┘
                  ┌─────────────────────────────────────────┐
   containers     │ Kali rolling / Arch images, network-    │  what cannot
                  │ isolated, for tools that cannot rebuild │  be rebuilt
                  └─────────────────────────────────────────┘
```

Kali is based on Debian *testing* (kali.org/docs/policy/kali-linux-relationship-with-debian).
Its current packages therefore target the testing suite, not trixie. Dropping the
Kali repository into a trixie system is exactly the mixing the specification
forbids, and it is how a stable system quietly becomes unstable. So:

- **Tier 1 — in the repository, rebuilt:** tools whose source and licence allow a
  rebuild against trixie. Same upstream, our packaging, our signature.
- **Tier 2 — in the repository, repackaged unchanged:** architecture-independent
  tools (scripts, wordlists, Python tools) that do not bind to a suite.
- **Tier 3 — containers:** tools that need Arch or Kali rolling. They run in a
  container image, never on the host package manager.

A tool's tier is a property of the catalogue entry, not of a moment in time.

---

## 4. The measurement contract

`src/vigil/checks.py` is the only place that decides a security state. Every
check returns a dict:

```python
{"id": "firewall", "title": "Firewall", "state": "unknown",
 "detail": "nftables tooling is not installed",
 "reason": "no nft binary, so the ruleset cannot be read",
 "measured_at": "02:37:24"}
```

- `state` is one of `ok`, `warn`, `fail`, `unknown`.
- `reason` is mandatory when `state == unknown`, and the surfaces must print it.
- `measured_at` is the moment of the run, printed next to the row.

Any new surface added to VIGIL consumes this contract; none of them may keep a
parallel idea of "looks fine".

---

## 5. Surfaces

### 5.1 Security panel (Built)
GTK3, `src/vigil/panel.py`. Header, summary card, six rows, footer. The header
mark is a button that opens the toolkit launcher. A faint dragon ghost sits
behind the content (alpha 0.10 peak, radial fade, bottom-right).

### 5.2 Toolkit launcher (Built)
`src/vigil/launcher.py`. A popover with a section rail, a search field, and a
dense list. Availability is `shutil.which()` at open time, printed as
"14 of 74 installed · checked HH:MM:SS". A ready row runs the binary in a
visible terminal through `src/bin/vigil-run`; a missing row is not clickable and
says why. Nothing runs as root, and a setuid binary asks first.

### 5.3 CLI (Built)
`src/bin/vigil` → `src/vigil/cli.py`. `status`, `checks --json`, `tools
list|search|info|install`. `install` goes through apt and therefore asks for
authorisation the normal way.

### 5.4 Security Center, Tool Manager, Guardian, Labs, AI (Designed)
Named in the specification, not built. Each needs a document before it needs
code; the order is in `docs/ROADMAP.md`-style phases inside the specification.

---

## 6. Trust boundaries

| Boundary | Rule |
|---|---|
| Catalogue → execution | only a bare binary name matching `^[A-Za-z0-9._+-]+$`; resolved with `which()`; executed as the user |
| Surface → package manager | the GUI never runs apt; it prints the command. `vigil tools install` runs apt with the user's own authorisation |
| Our repo → base | our packages must never replace a Debian base package; if a conflict appears, the tool moves to a container |
| Build machine → release | release artefacts are built on a machine with root and a network, then signed; this document never claims otherwise |

---

## 7. The development environment, inspected

This is a required Phase 1 deliverable, and it is also the honest limit on
everything above.

| Fact | Value | Consequence |
|---|---|---|
| Host | Ubuntu 22.04.5 LTS, kernel 7.3.4 | not Debian, so packages built here are not trixie packages |
| Privilege | no root | no debootstrap, no live-build, no mount, no loop devices |
| Network | only through approved tool calls | no apt, no mirror sync |
| Virtualisation | none | no boot test is possible here |
| GUI | Xvfb + xfce4-terminal available | the panel and the launcher can be run and photographed |

This section described the environment the ISO was *first* written in, where
none of those were available. It has since been built: `build/iso/build-iso.sh`
runs in a Debian trixie container in CI, on every push to main, and the image it
produces is published as a split release and booted under both firmwares. See
`docs/TESTING.md` §4 for which ISO tests have actually run.

---

## 8. What would make this architecture wrong

Written down so it can be checked against reality later:

- If a Kali or Parrot repository ever appears in the finished system's
  `sources.list`, the tool strategy failed and the base is compromised.
- If a surface ever shows a green state for a check that returned `unknown`, the
  measurement contract was broken and the panel is lying.
- If the launcher shows a tool as ready without `which()` finding it, the
  availability rule was replaced by a hard-coded list.
- If the ISO is announced before someone has booted it, Phase 7 was skipped.


## Lab entries: confine or say so (rule from the founder's source material, 16 Dec)

Any lab entry that appears in the interface must either actually confine what it opens
(a container, a VM, a namespace with no route out) or be labelled, in the interface, as a
launcher and not isolation. There is no lab interface in the build today, so nothing is
mislabelled; this paragraph exists so the first one cannot be added as a picture of
isolation. The source requirement is in `docs/CHECKLIST-FROM-SOURCE-MATERIAL.md` §E.
