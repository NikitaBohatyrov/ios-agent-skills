#!/usr/bin/env bash
# Run tests on the simulator. Short output; full log in build/logs/last-test.log.
#   scripts/test.sh                      unit tests only (fast; skips UI tests)
#   scripts/test.sh all                  every test target in the scheme
#   scripts/test.sh MyAppTests/LoginTests  one suite (or Target/Suite/testName)
# shellcheck source=common.sh
. "$(dirname "$0")/common.sh"

mkdir -p "$ROOT/build/TestResults"
BUNDLE="$ROOT/build/TestResults/$(date +%H%M%S)-$$.xcresult"
MODE="${1:-unit}"

case "$MODE" in
  all)
    set -- -resultBundlePath "$BUNDLE" ;;
  unit)
    if [ -n "${UNIT_TEST_TARGET:-}" ]; then
      set -- -resultBundlePath "$BUNDLE" "-only-testing:$UNIT_TEST_TARGET"
    else
      set -- -resultBundlePath "$BUNDLE"
    fi ;;
  *)
    set -- -resultBundlePath "$BUNDLE" "-only-testing:$MODE" ;;
esac

if xc test "$@"; then
  echo "TESTS PASSED ($MODE). Result bundle: ${BUNDLE#"$ROOT"/}"
else
  status=$?
  echo "TESTS FAILED ($MODE). Result bundle: ${BUNDLE#"$ROOT"/}" >&2
  if [ -d "$BUNDLE" ]; then
    xcrun xcresulttool get test-results summary --path "$BUNDLE" 2>/dev/null | head -c 4000 >&2 || true
  fi
  exit "$status"
fi
