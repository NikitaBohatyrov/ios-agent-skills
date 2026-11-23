#!/usr/bin/env bash
# Shared helpers for build.sh / test.sh / run.sh / shots.sh.
# Reads project facts from .kit.env (written by ios-project-setup/scripts/bootstrap.sh).
# Compatible with macOS's stock bash 3.2.
# shellcheck disable=SC2034
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ -f "$ROOT/.kit.env" ]; then
  # shellcheck disable=SC1091
  . "$ROOT/.kit.env"
fi

if [ -z "${SCHEME:-}" ] || { [ -z "${PROJECT:-}" ] && [ -z "${WORKSPACE:-}" ]; }; then
  echo "Missing .kit.env (SCHEME + PROJECT or WORKSPACE). Run bootstrap.sh from the ios-project-setup skill first." >&2
  exit 2
fi

DERIVED="${DERIVED:-$ROOT/build/DerivedData}"
CONFIGURATION="${CONFIGURATION:-Debug}"
LOG_DIR="$ROOT/build/logs"
mkdir -p "$LOG_DIR"

if [ -n "${WORKSPACE:-}" ]; then
  CONTAINER_FLAG="-workspace"; CONTAINER_PATH="$WORKSPACE"
else
  CONTAINER_FLAG="-project"; CONTAINER_PATH="$PROJECT"
fi

# Resolve the simulator UDID once (names can repeat across runtimes).
resolve_sim() {
  local devices
  devices="$(xcrun simctl list devices available -j)"
  if [ -n "${SIM_UDID:-}" ] && [[ "$devices" == *"\"$SIM_UDID\""* ]]; then
    return 0
  fi
  SIM_UDID="$(printf '%s' "$devices" | python3 -c '
import json, re, sys
name = sys.argv[1]
data = json.load(sys.stdin)["devices"]
best = None
for runtime, devs in data.items():
    m = re.search(r"iOS-(\d+)-(\d+)", runtime)
    if not m:
        continue
    version = (int(m.group(1)), int(m.group(2)))
    for d in devs:
        if d.get("name") == name and d.get("isAvailable", True):
            if best is None or version > best[0]:
                best = (version, d["udid"])
print(best[1] if best else "")
' "${SIM_NAME:-iPhone 17 Pro}")"
  if [ -z "$SIM_UDID" ]; then
    echo "No available simulator named '${SIM_NAME:-}'. Run: xcrun simctl list devices available" >&2
    exit 3
  fi
}

destination() {
  resolve_sim
  echo "platform=iOS Simulator,id=$SIM_UDID"
}

boot_sim() {
  local udid="${1:-$SIM_UDID}"
  xcrun simctl bootstatus "$udid" -b >/dev/null
}

# Pretty, short output for the agent; the full log stays in build/logs/.
beautify() {
  if command -v xcbeautify >/dev/null 2>&1; then
    local flags=""
    if xcbeautify --help 2>&1 | grep -q -- "--quieter"; then
      flags="--quieter"
    elif xcbeautify --help 2>&1 | grep -q -- "--quiet"; then
      flags="--quiet"
    fi
    if xcbeautify --help 2>&1 | grep -q -- "--disable-colored-output"; then
      flags="$flags --disable-colored-output"
    fi
    # shellcheck disable=SC2086
    xcbeautify $flags
  else
    { grep -E "error:|warning: |\*\* (BUILD|TEST)|Test (Case|Suite).*(failed|passed)|✘|✔|Executed" || true; }
  fi
}

# Run xcodebuild with the project's defaults. Usage: xc <action...> [extra args]
xc() {
  local log="$LOG_DIR/last-$1.log"
  set +e
  xcodebuild "$CONTAINER_FLAG" "$CONTAINER_PATH" \
    -scheme "$SCHEME" \
    -configuration "$CONFIGURATION" \
    -destination "$(destination)" \
    -derivedDataPath "$DERIVED" \
    -skipMacroValidation -skipPackagePluginValidation \
    COMPILER_INDEX_STORE_ENABLE=NO \
    "$@" 2>&1 | tee "$log" | beautify
  local status=${PIPESTATUS[0]}
  set -e
  if [ "$status" -ne 0 ]; then
    echo "xcodebuild $1 FAILED (exit $status). Full log: build/logs/last-$1.log" >&2
    echo "First errors:" >&2
    { grep -m 8 -E "error:|failed|Failing tests:|✘" "$log" || true; } >&2
  fi
  return "$status"
}

app_path() {
  local dir="$DERIVED/Build/Products/$CONFIGURATION-iphonesimulator"
  if [ -n "${APP_NAME:-}" ] && [ -d "$dir/$APP_NAME" ]; then
    echo "$dir/$APP_NAME"
    return 0
  fi
  find "$dir" -maxdepth 1 -name "*.app" ! -name "*-Runner.app" | head -n 1
}

install_and_launch() {
  local udid="$1"; shift
  local app
  app="$(app_path)"
  if [ -z "$app" ]; then
    echo "No built .app found in $DERIVED. Run scripts/build.sh first." >&2
    exit 4
  fi
  xcrun simctl install "$udid" "$app"
  xcrun simctl launch --terminate-running-process "$udid" "$BUNDLE_ID" "$@" >/dev/null
}
