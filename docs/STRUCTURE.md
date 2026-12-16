# VIGIL OS — Project structure

> **خلاصة بالعربي:** الشجرة المطلوبة في البرومبت مكتوبة تحت، وجنبها اللي موجود فعلاً
> النهاردة. مجلدات المشروع الحالي (`src/`, `brand/`, `base/`, `build/`, `docs/`)
> هتتنقل لأسمائها النهائية (`applications/`, `themes/`, `cli/`, `iso/` ...) عند أول
> إصدار، مش دلوقتي، لأن الحزم والسكربتات بتشاور على المسارات دي.

---

## 1. Target tree (specification §8)

```
vigil-os/
├── README.md
├── LICENSE
├── CONTRIBUTING.md
├── docs/            architecture, decisions, base, hardware, testing
├── build/           build scripts for packages and images
│   └── iso/         image build + verification
├── iso/             live-build configuration and hooks
├── packaging/       Debian packaging for our own packages
├── repository/      the signed apt repository we publish
├── kernel/          kernel config fragments, if we ever diverge
├── desktop/         XFCE configuration shipped as defaults
├── themes/          GTK theme, colours, fonts
├── icons/           VIGIL icon set
├── applications/    every first-party GUI application
├── security-center/ the panel (six checks)
├── tool-manager/    install / remove / versions / sources
├── ai-assistant/    local inference surface
├── lab-manager/     KVM/QEMU labs
├── network-monitor/ live network view
├── system-guardian/ FIM, services, hardening
├── update-manager/  updates and rollback
├── cli/             the vigil command
├── security/        checks, policies, hardening defaults
├── tests/           contract tests, smoke tests, ISO tests
├── scripts/         small operator scripts
├── configs/         system configuration shipped by packages
└── releases/        release artefacts and checksums
```

## 2. What exists today, and where it maps

| Today | Becomes | Status |
|---|---|---|
| `src/vigil/panel.py` | `security-center/panel.py` | Built |
| `src/vigil/launcher.py` | `tool-manager/launcher.py` | Built |
| `src/vigil/checks.py` | `security/checks.py` | Built |
| `src/vigil/cli.py`, `src/bin/vigil` | `cli/vigil` | Built |
| `src/bin/vigil-run` | `cli/vigil-run` | Built |
| `src/vigil/data/tools.json` | `tool-manager/catalogue.json` | Built |
| `brand/` | `themes/brand/`, `icons/` | Built |
| `base/` | `configs/base/` | Built (kali variant), Debian variant designed |
| `build/` (packages, signing) | `build/`, `packaging/` | Built |
| `build/out/repo/` | `repository/` | Built |
| `docs/` | `docs/` | Built (this file set) |
| — | `iso/` | Designed, script exists |
| — | `applications/`, `system-guardian/`, `lab-manager/`, `ai-assistant/`, `network-monitor/`, `update-manager/` | Designed only |
| — | `tests/` | Designed (see `TESTING.md`) |

## 3. Why the rename waits

The three packages and the build scripts reference `src/`, `brand/` and `base/`
by path. Renaming the tree tonight would break the build that produced the
verified packages, for no benefit: nobody outside this repository consumes these
paths yet. The rename is a mechanical commit at the first release, and
`docs/STRUCTURE.md` is the mapping that makes it safe.

Rule for the interim: **new work goes into the target names where a directory
already exists** (`docs/`, `build/iso/`), and into the current names where it
would otherwise fork the tree (`src/vigil/`).

## 4. Conventions

- One package per directory under `packaging/`, one `control` file each, built
  by `build/build-packages.sh` — no hand-rolled `dpkg-deb` invocations elsewhere.
- Every shipped path is declared in the package, never created at runtime.
- `docs/` is the source of truth for decisions. If code and a document disagree,
  the document is wrong until someone changes it in the same commit.
- Nothing in `src/` may import from another application's directory; shared code
  lives in `src/vigil/` (`checks.py`, `ui.py`).
