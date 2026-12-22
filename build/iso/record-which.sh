#!/bin/sh
# Which recording this run is.
#
#   MODE=image  boot the published ISO in QEMU and record it (the default)
#   MODE=apps   record the same programs running on the runner itself, for the
#               surfaces the guest cannot be driven through yet
#
# Both produce raw.mkv in the same place, so the cutting is the same for either.
set -eu
if [ "${MODE:-image}" = "apps" ]; then
    OUT="${RUNNER_TEMP:-/tmp}/record/work"
    mkdir -p "$OUT"
    exec bash "$GITHUB_WORKSPACE/tools/qa/record-apps.sh" "$OUT"
fi
exec bash "$GITHUB_WORKSPACE/build/iso/record-tour.sh" "${ISO:?}" "${RUNNER_TEMP:-/tmp}/record/work"
