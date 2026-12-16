# configs/: one tree, two consumers

There are two config trees here and the difference between them is a rule, not a
convenience:

    configs/desktop/        what an installed system gets. The installer copies
                            this tree into /mnt and nothing else.
    configs/desktop-live/   what only makes sense on the live image: autologin,
                            the serial-console probe. The ISO build copies it
                            after configs/desktop; the installer never does.

Both consumers read the same files, so nothing is duplicated and there is no
exclusion list that grows as live-only files are added:

| consumer | copies |
|---|---|
| the ISO build (`build/iso/build-iso.sh`, hook `0100-vigil`) | `configs/desktop/` then `configs/desktop-live/` |
| the installer (`installplan.main_plan`) | `configs/desktop/` only |

The consequence worth stating: an installed VIGIL has no autologin, ever. Not
because the installer deletes a file, but because autologin lives in a tree the
installer does not copy. `configs/desktop-live/etc/lightdm/lightdm.conf.d/50-vigil-autologin.conf`
is the only place `autologin-user` is set anywhere in this repository.

Nothing else belongs in either tree: capture scripts, the tour harness and the
asset generators are in `tools/` (`tools/qa/`, `tools/assets/`), because they are
how the build is inspected, not what it ships.
