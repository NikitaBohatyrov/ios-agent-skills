#!/usr/bin/env bash
# Screenshot the app on several simulators (small + large iPhone by default) for layout checks
# and README images. Clean 9:41 status bar.
#   scripts/shots.sh home                                   launch normally, label "home"
#   scripts/shots.sh profile -screen Profile -mock YES      open a screen via the DEBUG router
#   APPEARANCE=dark scripts/shots.sh home-dark              dark mode
#   SHOT_DELAY=5 scripts/shots.sh ...                       wait longer before the screenshot
# Simulators come from SHOT_SIMS in .kit.env ("Name 1;Name 2"). Output: artifacts/shots/<label>/
# shellcheck source=common.sh
. "$(dirname "$0")/common.sh"

LABEL="${1:-shot}"
[ $# -gt 0 ] && shift
OUT="$ROOT/artifacts/shots/$LABEL"
mkdir -p "$OUT"

xc build

IFS=';' read -r -a NAMES <<< "${SHOT_SIMS:-${SIM_NAME:-iPhone 17 Pro}}"
for name in "${NAMES[@]}"; do
  [ -z "$name" ] && continue
  SIM_NAME="$name"; SIM_UDID=""
  resolve_sim
  boot_sim "$SIM_UDID"
  xcrun simctl status_bar "$SIM_UDID" override --time "9:41" --batteryState charged --batteryLevel 100 \
    --cellularMode active --cellularBars 4 --wifiBars 3 >/dev/null 2>&1 || true
  xcrun simctl ui "$SIM_UDID" appearance "${APPEARANCE:-light}" >/dev/null 2>&1 || true
  install_and_launch "$SIM_UDID" "$@"
  sleep "${SHOT_DELAY:-3}"
  file="$OUT/$(echo "$name" | sed -E 's/[^A-Za-z0-9]+/-/g; s/-+$//').png"
  xcrun simctl io "$SIM_UDID" screenshot --type=png "$file" >/dev/null 2>&1
  echo "SHOT ${file#"$ROOT"/}"
done
