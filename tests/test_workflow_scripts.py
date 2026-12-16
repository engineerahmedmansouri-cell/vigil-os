"""No long shell blocks inside workflow YAML.

Every failure of this shape today came from a string inside a string inside a
string: `sh -c '...'` inside a systemd unit's ExecStart, `\\$` escaping that
systemd did not understand, and a single-quoted container script whose comment
contained an apostrophe. The apostrophe ended the quote, the runner executed the
rest of the container's script itself, and the failure read
"/work/build-packages.log: No such file or directory".

The fix is not to be careful with quotes. It is to not have the nested string:
a script in a file, called by its path, cannot be quoted twice, can be run by
hand, and can be read by a person.

This test enforces that for new work. The blocks that still exist are listed
below with the file each one should become; the list may only shrink.
"""
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORKFLOWS = os.path.join(ROOT, ".github", "workflows")

# A `run: |` block longer than this many lines is a script, and a script belongs
# in a file. Ten is generous: an apt-get line or a two-line guard is not a
# script.
MAX_INLINE_LINES = 10

# The blocks that still live in a workflow, by "<workflow>:<step name>", each
# with the file it should become. This list only shrinks: adding to it means
# writing the reason into the test, which is the point.
DEBT = {
    "install-test.yml:The harness's own prerequisites, before a disk is made":
        "build/iso/install-prerequisites.sh",
    "install-test.yml:Build the base images":
        "build/iso/install-make-images.sh",
    "install-test.yml:The failure cases, before anything is allowed to work":
        "build/iso/install-failure-cases.sh",
    "install-test.yml:The three checks that make the login proof mean something":
        "build/iso/install-sudo-checks.sh",
    "install-test.yml:Boot the installed disk, no ISO, no network":
        "build/iso/install-boot-and-authenticate.sh",
    "boot-test.yml:Fetch the ISO and its published hash":
        "build/iso/boot-fetch.sh",
    "boot-test.yml:Hog test verdict":
        "build/iso/boot-hog-verdict.sh",
    "build-iso.yml:Build the image, inside a Debian trixie container":
        "build/iso/build-in-container.sh",
    "build-iso.yml:Reclaim disk on the runner":
        "build/iso/runner-reclaim-disk.sh",
    "build-iso.yml:What the build needs, and whether this runner can give it":
        "build/iso/runner-capabilities.sh",
    "build-iso.yml:Copy the kit to the scratch disk":
        "build/iso/runner-copy-kit.sh",
    "build-iso.yml:Say what came out":
        "build/iso/build-report.sh",
    "build-iso.yml:Attach the ISO to a GitHub Release":
        "build/iso/build-publish.sh",
    "install-test.yml:What this job needs":
        "build/iso/install-prerequisites.sh",
}


def steps_with_run_blocks(path):
    """(step name, line count) for every `run:` block in a workflow file."""
    out = []
    name = ""
    lines = open(path, encoding="utf-8").read().splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^\s*- name:\s*(.+?)\s*$", line)
        if m:
            name = m.group(1)
        if re.match(r"^\s*run:\s*[|>]\s*$", line):
            indent = len(line) - len(line.lstrip())
            count = 0
            j = i + 1
            while j < len(lines):
                nxt = lines[j]
                if nxt.strip() == "":
                    j += 1
                    continue
                if len(nxt) - len(nxt.lstrip()) <= indent:
                    break
                count += 1
                j += 1
            out.append((name, count))
            i = j
            continue
        i += 1
    return out


class NoLongInlineShell(unittest.TestCase):
    def test_every_long_block_is_known_debt(self):
        offenders = []
        for name in sorted(os.listdir(WORKFLOWS)):
            if not name.endswith((".yml", ".yaml")):
                continue
            path = os.path.join(WORKFLOWS, name)
            for step, count in steps_with_run_blocks(path):
                if count <= MAX_INLINE_LINES:
                    continue
                key = "%s:%s" % (name, step)
                if key in DEBT:
                    continue
                offenders.append("%s has %d lines of shell in %r; it belongs in "
                                 "%s" % (name, count, step, DEBT.get(key, "a script")))
        self.assertEqual([], offenders,
                         "inline shell longer than %d lines in a workflow; put it "
                         "in a file under build/iso/ and call it by path"
                         % MAX_INLINE_LINES)

    def test_the_debt_list_only_shrinks(self):
        """A listed block that is gone or shortened must leave the list."""
        stale = []
        for key in DEBT:
            name, step = key.split(":", 1)
            path = os.path.join(WORKFLOWS, name)
            if not os.path.exists(path):
                stale.append(key)
                continue
            found = dict(steps_with_run_blocks(path))
            if step not in found or found[step] <= MAX_INLINE_LINES:
                stale.append(key)
        self.assertEqual([], stale,
                         "these blocks are no longer inline; remove them from DEBT")

    def test_the_scripts_that_replaced_them_are_executable(self):
        for script in sorted(set(DEBT.values())):
            path = os.path.join(ROOT, script)
            if not os.path.exists(path):
                continue
            self.assertTrue(os.access(path, os.X_OK),
                            "%s is called from a workflow and is not executable"
                            % script)


if __name__ == "__main__":
    unittest.main()


class WorkflowsThatRunRepoScriptsCheckOut(unittest.TestCase):
    """A workflow that runs a file from the repository has to check the
    repository out first. Boot test 18 did not, and died with
    `bash: .../build/iso/boot-and-watch.sh: No such file or directory`."""

    def test_every_workflow_that_names_the_workspace_checks_out(self):
        offenders = []
        for name in sorted(os.listdir(WORKFLOWS)):
            if not name.endswith((".yml", ".yaml")):
                continue
            text = open(os.path.join(WORKFLOWS, name), encoding="utf-8").read()
            if "GITHUB_WORKSPACE" not in text and "build/iso/" not in text:
                continue
            if "actions/checkout" not in text:
                offenders.append(name)
        self.assertEqual([], offenders,
                         "these workflows use files from the repository without "
                         "checking it out")
