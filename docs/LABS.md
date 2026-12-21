# Labs

A lab is a directory a tool runs inside, so that a tool you do not trust has
somewhere to run that is not your home directory.

```sh
vigil lab new sample          # make one
vigil lab run sample objdump -d /work/sample.bin
vigil lab list
vigil lab destroy sample
```

In the launcher's advanced view, the **LAB** button on a tool does the same thing
with a lab named after the tool (`radare2-lab`), so a second run lands in the
same place and the work is still there.

## What a lab actually does

| Layer | What it means | When it is on |
|---|---|---|
| Its own home | `HOME`, `XDG_*` and `TMPDIR` point inside the lab. A tool that writes to `~/.config` writes into the lab. | Always. |
| Its own working directory | The tool starts in `<lab>/work`, not in your home. | Always. |
| No network | The command runs inside a user namespace with a network namespace of its own, so it has no interface and no route. | When `unshare --user --map-root-user --net true` succeeds on this kernel. |
| Memory ceiling | The launcher's guard still wraps the run, so a tool that eats the machine is stopped and the stop is recorded. | When the tool is started from the launcher. |

`vigil lab run` prints which of these were in force for that run. When the
network layer could not be taken away, the sentence says so instead of implying
it was:

```
ran inside lab demo with a home of its own; the network was NOT taken away -
this kernel will not give an unprivileged user namespace a network of its own
```

That distinction is the whole point of printing a sentence: a sandbox that
quietly runs with one layer missing is worse than no sandbox, because the person
in front of it believes they are covered.

## What a lab is not

- **Not a virtual machine.** There is no guest kernel. A kernel bug that escapes
  a user namespace escapes a lab. The Lab Manager in the source material shows
  six VMs with snapshots and rollback; that is not this and is not built.
- **Not a rollback.** There are no snapshots. `vigil lab destroy` deletes the
  lab, and that is all it does.
- **Not a guarantee against a determined sample.** It raises the cost of an
  accident and keeps a tool's mess out of your files. It is not a malware
  analysis appliance.

## Where the labs live

`~/VIGIL/labs/<name>/`, with `home/` and `work/` inside, mode 0700. Not under
`/tmp`, because a lab is something a person expects to find again tomorrow.
`VIGIL_LAB_ROOT` moves the whole set for a test.

## What has been verified

- 15 unit tests on the parts that decide: lab names (a name that is a path is
  refused, and `destroy` refuses anything that is not a direct child of the lab
  root), the plan (HOME and the working directory are inside the lab, the real
  home is never handed over, the network prefix is present exactly when the
  probe says it works), and the two sentences.
- A real run on the build machine: `vigil lab run demo sh -c 'echo $HOME; pwd'`
  printed the lab's home and the lab's work directory, and the run reported no
  network, because this kernel allows unprivileged user namespaces.
- **Not verified on a booted VIGIL image.** The install and boot tests have not
  run a lab. Until one does, treat this as built and unit-tested, not as proven
  on the distro.
