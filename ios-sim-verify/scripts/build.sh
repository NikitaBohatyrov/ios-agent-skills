#!/usr/bin/env bash
# Build the app for the simulator. Short output; full log in build/logs/last-build.log.
#   scripts/build.sh            incremental build
#   scripts/build.sh clean      clean, then build
# shellcheck source=common.sh
. "$(dirname "$0")/common.sh"

if [ "${1:-}" = "clean" ]; then
  shift
  xc clean build "$@"
else
  xc build "$@"
fi
echo "BUILD OK -> $(app_path)"
