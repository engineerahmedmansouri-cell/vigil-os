# CI — building the ISO on a GitHub runner

ملخص بالعربي: المكنة اللي اتبنى عليها الكيت مالهاش root ومفيهاش live-build، فالصورة عمرها
ما اتبنت. الرانر بتاع GitHub عنده root، وده الحاجة الوحيدة اللي سكربت البناء بيصرّ عليها.
الورك فلو موجود في `.github/workflows/build-iso.yml`، **واتجهّز وماتشغّلش ولا مرة**،
والريبو لسه ما اتعملش وما اتحطّش عليه حاجة.

## What the workflow does

`.github/workflows/build-iso.yml`, one job, `ubuntu-latest`, 120 minute timeout, triggered by
manual dispatch and by a push to `main` only. No matrix, no schedule, no extra jobs, so it
stays inside the free tier's shape.

1. **Preflight, before anything is attempted.** Installs `live-build`, `debootstrap`,
   `squashfs-tools`, `xorriso`, `gpgv`, `curl`; checks each one is on `PATH` afterwards.
   Then it checks the two things the build script will check again later: that it can get
   root, and that there is enough disk.
2. **Disk, measured not assumed.** `build/iso/build-iso.sh` refuses to start unless the
   directory it runs from has 20 GB free (`df -BG` on `$PWD`). The runner's workspace lives
   on a small volume, so the workflow measures `/mnt`, the workspace and `/tmp`, picks the
   largest, and copies the kit there. If the largest is under 20 GB it stops with a message
   naming the number it found, instead of dying near the end.
3. **The signature gate is not bypassed.** The script verifies our repository with `gpgv`
   before putting anything into an image, so the signed repo has to be committed:
   `build/out/repo/dists/stable/InRelease`, `vigil-archive-keyring.gpg` and the three
   `.deb` files. The workflow checks those exist and fails with a plain message if not.
   It holds no private key and signs nothing.
4. **Root, honestly.** The script tests `id -u` and stops if it is not 0. The runner's
   default user is not root, so the build runs as `sudo -E env "PATH=$PATH" bash
   build/iso/build-iso.sh`. That is real root; the check in the script is untouched.
5. **Output.** The ISO is hashed, and both the ISO and `ISO.sha256` are uploaded as the
   `vigil-os-iso` artifact with 7 day retention. The build log is uploaded separately with
   `if: always()`, so a failed build still leaves its log.

## What has been checked, and what has not

- YAML parses, and every `run:` block passes `bash -n`. That is syntax, not a run.
- **The workflow has never executed.** It has not been run on GitHub, because the
  repository does not exist and nothing has been pushed.
- Disk numbers on `ubuntu-latest` vary by image and are not guaranteed. The workflow
  measures at run time and fails early with the number it saw, which is the honest way to
  handle a number nobody here can pin down.

## Two things to decide before the first run

1. **Artifact size.** A Debian live image is roughly 2-3 GB. That fits an artifact, but it
   counts against the account's Actions storage, and on a free plan that is a real limit.
   If it bites, the same workflow can attach the ISO to a GitHub Release instead, which is
   not storage-metered the same way. That change is one step and has not been made.
2. **Who signs.** The workflow uses the repository as committed. If the sources change, the
   packages and `InRelease` must be rebuilt and re-signed locally first, because the private
   key stays on the build machine and is not in the kit and not in the repository.

## What it would take to try it

```
# on the account that owns the repo
gh repo create vigil-os --private --source . --remote origin
git add .github/workflows/build-iso.yml && git commit -m "ci: build the ISO on a runner"
git push -u origin main
gh run watch
```

Nothing above has been run. No repository was created and nothing was pushed.
