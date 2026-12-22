#!/bin/sh
# The soak's verdict, read from the serial log.
#
# In a script rather than inline in the workflow: inline shell in YAML is a
# string inside a string inside a string, and that shape has broken this project
# before. It also has to fail in three different ways, and each of them has to say
# which one happened:
#   - the soak never started (no trigger reached the guest);
#   - the soak started and never finished (qemu died, or the wait was too short);
#   - the soak finished and failed, with the reason the guest gave.
# A run where the soak did not happen is not a pass.
set -eu
WORK=${1:-${RUNNER_TEMP:-/tmp}/boot-test}
cd "$WORK"
echo "--- soak samples:"
grep -E '^soak t=|^=== soak' serial.log || true
if ! grep -q -- '=== soak start' serial.log; then
    echo "::error::the soak never started: the guest found no soak request in fw_cfg, on the kernel command line, or in the SMBIOS strings (product_version should read soak=<seconds>)"
    exit 1
fi
if ! grep -q -- '=== soak end' serial.log; then
    echo "::error::the soak started and never finished: no verdict was produced"
    exit 1
fi
if grep -q -- '=== soak end verdict=FAIL' serial.log; then
    echo "::error::the soak failed: $(grep -o 'why=.*' serial.log | tail -1)"
    exit 1
fi
grep -o -- '=== soak end verdict=PASS.*' serial.log | tail -1
