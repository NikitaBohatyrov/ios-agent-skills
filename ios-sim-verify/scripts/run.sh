#!/usr/bin/env bash
# Build, install and launch on the default simulator, then bring Simulator to the front.
#   scripts/run.sh                          normal launch
#   scripts/run.sh -screen Profile -mock YES  open one screen directly with mock data (DEBUG router)
#   NO_BUILD=1 scripts/run.sh ...           skip the build step
# shellcheck source=common.sh
. "$(dirname "$0")/common.sh"

resolve_sim
boot_sim "$SIM_UDID"
if [ "${NO_BUILD:-0}" != "1" ]; then
  xc build
fi
install_and_launch "$SIM_UDID" "$@"
open -a Simulator >/dev/null 2>&1 || true
echo "RUNNING $BUNDLE_ID on ${SIM_NAME:-$SIM_UDID} $*"
