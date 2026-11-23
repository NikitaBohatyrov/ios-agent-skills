#!/usr/bin/env bash
# Screenshot one screen across text sizes x pseudo-languages x devices, so layout problems
# (truncation, clipping, overlap, non-localized text, RTL mistakes) show up before translators do.
#
#   scripts/l10n_matrix.sh home -screen Home -mock YES
#   COMBOS="l:base ax5:double" scripts/l10n_matrix.sh home -screen Home -mock YES
#   DEVICES="iPhone SE (3rd generation);iPhone 17 Pro Max" scripts/l10n_matrix.sh ...
#   COMBOS="l:lang-de ax3:lang-de" scripts/l10n_matrix.sh ...      (once German exists)
#
# COMBOS = space-separated <size>:<mode>.
#   sizes: xs s m l xl xxl xxxl ax1 ax2 ax3 ax4 ax5   (l = default system size, ax5 = largest)
#   modes: base      English as shipped
#          bounded   every localized string wrapped in [# #]: plain text = NOT localized,
#                    a missing "#]" = truncated
#          double    every localized string doubled: simulates long languages (de, fi, ru)
#          accented  accented pseudo-language: catches fonts/clipping with diacritics
#          rtl       right-to-left pseudo-language: mirrored layout
#          lang-xx   a real language that exists in the catalog, e.g. lang-de, lang-ar
# DEVICES = ";"-separated simulator names (default: first entry of SHOT_SIMS = the smallest iPhone).
# Output: artifacts/l10n/<label>/<device>__<size>__<mode>.png + index.html (open it in a browser).
# Needs scripts/common.sh from the ios-sim-verify skill (bootstrap copies it).
# shellcheck source=common.sh
. "$(dirname "$0")/common.sh"

LABEL="${1:-screen}"
[ $# -gt 0 ] && shift
COMBOS="${COMBOS:-l:base l:bounded l:double l:rtl ax3:base ax5:base}"
SHOT_SIMS_VALUE="${SHOT_SIMS:-}"
DEFAULT_DEVICE="${SHOT_SIMS_VALUE%%;*}"
DEVICES="${DEVICES:-${DEFAULT_DEVICE:-${SIM_NAME:-iPhone 17 Pro}}}"
OUT="$ROOT/artifacts/l10n/$LABEL"
mkdir -p "$OUT"

size_value() {
  case "$1" in
    xs) echo extra-small ;; s) echo small ;; m) echo medium ;; l) echo large ;;
    xl) echo extra-large ;; xxl) echo extra-extra-large ;; xxxl) echo extra-extra-extra-large ;;
    ax1) echo accessibility-medium ;; ax2) echo accessibility-large ;; ax3) echo accessibility-extra-large ;;
    ax4) echo accessibility-extra-extra-large ;; ax5) echo accessibility-extra-extra-extra-large ;;
    *) echo "unknown size '$1' (xs s m l xl xxl xxxl ax1-ax5)" >&2; exit 2 ;;
  esac
}

mode_args() {
  case "$1" in
    base) echo "-AppleLanguages (en)" ;;
    bounded) echo "-AppleLanguages (en) -NSSurroundLocalizedStrings YES" ;;
    double) echo "-AppleLanguages (en) -NSDoubleLocalizedStrings YES" ;;
    accented) echo "-AppleLanguages (en) -NSAccentuateLocalizedStrings YES" ;;
    rtl) echo "-AppleLanguages (en) -AppleTextDirection YES -NSForceRightToLeftWritingDirection YES" ;;
    lang-*) echo "-AppleLanguages (${1#lang-}) -AppleLocale ${1#lang-}" ;;
    *) echo "unknown mode '$1' (base bounded double accented rtl lang-xx)" >&2; exit 2 ;;
  esac
}

for combo in $COMBOS; do   # validate before spending time on a build
  size_value "${combo%%:*}" >/dev/null
  mode_args "${combo#*:}" >/dev/null
done

xc build

UDIDS_USED=""
cleanup() {
  for u in $UDIDS_USED; do
    xcrun simctl ui "$u" content_size large >/dev/null 2>&1 || true
  done
}
trap cleanup EXIT

IFS=';' read -r -a DEVICE_LIST <<< "$DEVICES"
SHOTS=()
for device in "${DEVICE_LIST[@]}"; do
  [ -z "$device" ] && continue
  SIM_NAME="$device"; SIM_UDID=""
  resolve_sim
  boot_sim "$SIM_UDID"
  UDIDS_USED="$UDIDS_USED $SIM_UDID"
  xcrun simctl status_bar "$SIM_UDID" override --time "9:41" --batteryState charged --batteryLevel 100 \
    --cellularMode active --cellularBars 4 --wifiBars 3 >/dev/null 2>&1 || true
  dev_slug="$(echo "$device" | sed -E 's/[^A-Za-z0-9]+/-/g; s/-+$//')"
  for combo in $COMBOS; do
    size="${combo%%:*}"; mode="${combo#*:}"
    xcrun simctl ui "$SIM_UDID" content_size "$(size_value "$size")" >/dev/null
    # shellcheck disable=SC2046  # mode_args is meant to split into separate launch arguments
    install_and_launch "$SIM_UDID" $(mode_args "$mode") "$@"
    sleep "${SHOT_DELAY:-2.5}"
    file="$OUT/${dev_slug}__${size}__${mode}.png"
    xcrun simctl io "$SIM_UDID" screenshot --type=png "$file" >/dev/null 2>&1
    SHOTS+=("$(basename "$file")|$device|$size|$mode")
    echo "SHOT ${file#"$ROOT"/}"
  done
done

{
  echo "<!doctype html><meta charset=utf-8><title>l10n matrix - $LABEL</title>"
  echo "<style>body{font:14px -apple-system,sans-serif;margin:16px;background:#f4f4f6}"
  echo ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px}"
  echo "figure{margin:0;background:#fff;border-radius:12px;padding:8px}img{width:100%;border-radius:8px}"
  echo "figcaption{padding:6px 2px;color:#333}</style>"
  echo "<h1>$LABEL</h1><p>bounded: plain text = not localized, missing #] = truncated. double: long languages. rtl: mirrored.</p><div class=grid>"
  for s in ${SHOTS[@]+"${SHOTS[@]}"}; do
    IFS='|' read -r f d z m <<< "$s"
    echo "<figure><a href=\"$f\"><img src=\"$f\" loading=lazy></a><figcaption>$d - $z - $m</figcaption></figure>"
  done
  echo "</div>"
} > "$OUT/index.html"
echo "SHEET ${OUT#"$ROOT"/}/index.html (${#SHOTS[@]} shots)"
