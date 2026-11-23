#!/usr/bin/env bash
# Make an iOS project ready for agentic work. Safe to re-run; works on new and existing projects.
#
#   bootstrap.sh <project dir>                   detect project, write config, link skills, agent workflow
#   bootstrap.sh <project dir> --private         keep all tooling local (.git/info/exclude), nothing to commit
#   bootstrap.sh <project dir> --sim "iPhone 17" pick the main simulator yourself
#   bootstrap.sh <project dir> --skills copy     vendor skill copies into .claude/skills (commit them)
#                              --skills none     don't install skills into the project (you use ~/.claude/skills)
#   bootstrap.sh <project dir> --debug-launch    add the DEBUG screen router even to an existing project
#   bootstrap.sh <project dir> --minimal         skip the agent workflow (orchestrator, time guard, review gate)
#   bootstrap.sh <project dir> --force           overwrite kit files written by an earlier run
#
# Team mode (default): CLAUDE.md, .claude/settings.json, .claude/agents/, .mcp.json, scripts/, .agents/config.json,
# .agents/learnings.md and .agents/bin/ are meant to be committed; machine-specific files (.kit.env,
# .mobilebuildmcp/, .claude/settings.local.json, linked .claude/skills/) are git-ignored.
# Never overwrites your own files (it writes <file>.kit-new instead) unless --force; .claude/settings.json
# is merged (permission lists are unioned, your keys win).
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILLS_ROOT="$(cd "$SKILL_DIR/.." && pwd)"
TEMPLATES="$SKILL_DIR/templates"

PROJ_DIR=""
SIM_OVERRIDE=""
PRIVATE=0
SKILLS_MODE="link"
DEBUG_LAUNCH=0
MINIMAL=0
FORCE=0

die() { echo "bootstrap: $*" >&2; exit 1; }
say() { echo "• $*"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --sim) SIM_OVERRIDE="$2"; shift ;;
    --private) PRIVATE=1 ;;
    --skills) SKILLS_MODE="$2"; shift ;;
    --debug-launch) DEBUG_LAUNCH=1 ;;
    --minimal) MINIMAL=1 ;;
    --force) FORCE=1 ;;
    --commit-tooling) die "--commit-tooling is now the default (team mode); use --private for local-only tooling" ;;
    --hours) die "--hours moved to ios-orchestrator deadline mode: orchestrate.py deadline <run> --in 4h" ;;
    -h|--help) sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) die "unknown option $1" ;;
    *) PROJ_DIR="$1" ;;
  esac
  shift
done

case "$SKILLS_MODE" in link|copy|none) ;; *) die "--skills must be link, copy or none" ;; esac
[ -n "$PROJ_DIR" ] || die "usage: bootstrap.sh <project dir> [--private] [--sim NAME] [--skills link|copy|none] [--debug-launch] [--minimal] [--force]"
[ -d "$PROJ_DIR" ] || die "not a folder: $PROJ_DIR"
PROJ_DIR="$(cd "$PROJ_DIR" && pwd)"
cd "$PROJ_DIR"
command -v xcodebuild >/dev/null || die "xcodebuild not found - install Xcode and run xcode-select."

FRESH=0
if [ ! -d "$PROJ_DIR/.git" ] || ! git -C "$PROJ_DIR" rev-parse --verify -q HEAD >/dev/null 2>&1; then FRESH=1; fi

# ---------------------------------------------------------------- 1. find the Xcode container
WORKSPACE="$(find . -maxdepth 2 -name '*.xcworkspace' -not -path '*.xcodeproj/*' -not -path './.*' | head -n 1)"
PROJECT="$(find . -maxdepth 2 -name '*.xcodeproj' -not -path './.*' | head -n 1)"
WORKSPACE="${WORKSPACE#./}"
PROJECT="${PROJECT#./}"
[ -n "$PROJECT$WORKSPACE" ] || die "no .xcodeproj in $PROJ_DIR. Create it in Xcode first: File > New > Project > iOS App (SwiftUI, Swift Testing)."
if [ -n "$WORKSPACE" ]; then
  CONTAINER_FLAG="-workspace"; CONTAINER_PATH="$WORKSPACE"; CONTAINER_KEY="workspacePath"
else
  CONTAINER_FLAG="-project"; CONTAINER_PATH="$PROJECT"; CONTAINER_KEY="projectPath"
fi
say "Xcode container: $CONTAINER_PATH"

# ---------------------------------------------------------------- 2. scheme + test target
LIST_JSON="$(xcodebuild -list -json "$CONTAINER_FLAG" "$CONTAINER_PATH" 2>/dev/null)" || die "xcodebuild -list failed. Open the project in Xcode once, then retry."
read_list() {
  printf '%s' "$LIST_JSON" | python3 -c '
import json, os, sys
d = json.load(sys.stdin)
info = d.get("project") or d.get("workspace") or {}
schemes = info.get("schemes", [])
targets = info.get("targets", [])
base = os.path.splitext(os.path.basename(sys.argv[1]))[0]
scheme = base if base in schemes else (schemes[0] if schemes else "")
unit = next((t for t in targets if t.endswith("Tests") and not t.endswith("UITests")), "")
print(scheme)
print(unit)
' "$CONTAINER_PATH"
}
LIST_OUT="$(read_list)"
SCHEME="$(printf '%s\n' "$LIST_OUT" | sed -n 1p)"
UNIT_TEST_TARGET="$(printf '%s\n' "$LIST_OUT" | sed -n 2p)"
[ -n "$SCHEME" ] || die "no scheme found. In Xcode: Product > Scheme > Manage Schemes, tick 'Shared', then retry."
say "Scheme: $SCHEME   unit tests: ${UNIT_TEST_TARGET:-none}"

# ---------------------------------------------------------------- 3. build settings
SETTINGS_JSON="$(xcodebuild -showBuildSettings -json "$CONTAINER_FLAG" "$CONTAINER_PATH" -scheme "$SCHEME" \
  -destination 'generic/platform=iOS Simulator' 2>/dev/null)" || die "could not read build settings for $SCHEME."
SETTINGS_OUT="$(printf '%s' "$SETTINGS_JSON" | python3 -c '
import json, sys
entries = json.load(sys.stdin)
app = next((e["buildSettings"] for e in entries
            if e.get("buildSettings", {}).get("WRAPPER_EXTENSION") == "app"
            or e.get("buildSettings", {}).get("PRODUCT_TYPE") == "com.apple.product-type.application"),
           entries[0]["buildSettings"] if entries else {})
for k in ("PRODUCT_BUNDLE_IDENTIFIER", "FULL_PRODUCT_NAME", "PRODUCT_NAME", "IPHONEOS_DEPLOYMENT_TARGET", "TARGET_NAME"):
    print(app.get(k, ""))
')"
BUNDLE_ID="$(printf '%s\n' "$SETTINGS_OUT" | sed -n 1p)"
APP_NAME="$(printf '%s\n' "$SETTINGS_OUT" | sed -n 2p)"
PRODUCT_NAME="$(printf '%s\n' "$SETTINGS_OUT" | sed -n 3p)"
DEPLOYMENT_TARGET="$(printf '%s\n' "$SETTINGS_OUT" | sed -n 4p)"
TARGET_NAME="$(printf '%s\n' "$SETTINGS_OUT" | sed -n 5p)"
XCODE_VERSION="$(xcodebuild -version 2>/dev/null | head -n 1 | sed 's/Xcode //')"
say "App: $APP_NAME  bundle id: $BUNDLE_ID  iOS $DEPLOYMENT_TARGET+  Xcode $XCODE_VERSION"

# ---------------------------------------------------------------- 4. simulators
SIM_OUT="$(xcrun simctl list devices available -j | python3 -c '
import json, re, sys
override = sys.argv[1]
data = json.load(sys.stdin)["devices"]
by_runtime = []
for runtime, devs in data.items():
    m = re.search(r"iOS-(\d+)-(\d+)", runtime)
    if m:
        by_runtime.append(((int(m.group(1)), int(m.group(2))), [d["name"] for d in devs if d.get("isAvailable", True)]))
by_runtime.sort(reverse=True)
newest = by_runtime[0][1] if by_runtime else []
every = [n for _, names in by_runtime for n in names]
# Patterns instead of a fixed list of model names, so new device generations are picked without an update.
def generation(name):
    m = re.search(r"iPhone (\d+)", name)
    return int(m.group(1)) if m else 0
def best(pattern, pool):
    hits = sorted((n for n in pool if re.search(pattern, n)), key=generation, reverse=True)
    return hits[0] if hits else ""
iphones = [n for n in newest if n.startswith("iPhone")]
main = (override or best(r"^iPhone \d+ Pro$", iphones) or best(r"^iPhone \d+$", iphones)
        or best(r"^iPhone(?!.*(Duo|Fold))", iphones) or (iphones[0] if iphones else ""))
small = best(r"SE|mini|^iPhone \d+e$", iphones) or best(r"SE|mini", [n for n in every if n.startswith("iPhone")])
large = best(r"Pro Max|Plus|^iPhone Air", iphones)
shots = [s for s in (small, main, large) if s]
seen = []
for s in shots:
    if s not in seen:
        seen.append(s)
print(main)
print(";".join(seen))
' "$SIM_OVERRIDE")"
SIM_NAME="$(printf '%s\n' "$SIM_OUT" | sed -n 1p)"
SHOT_SIMS="$(printf '%s\n' "$SIM_OUT" | sed -n 2p)"
[ -n "$SIM_NAME" ] || die "no iPhone simulator available. Xcode > Settings > Components, or: xcodebuild -downloadPlatform iOS"
say "Simulator: $SIM_NAME   size checks: $SHOT_SIMS"

DERIVED="$PROJ_DIR/build/DerivedData"
CONTAINER_ABS="$PROJ_DIR/$CONTAINER_PATH"

# ---------------------------------------------------------------- 5. write files
export APP_NAME_DISPLAY="${PRODUCT_NAME:-$SCHEME}" XCODE_VERSION SCHEME BUNDLE_ID DEPLOYMENT_TARGET SIM_NAME \
  SHOT_SIMS UNIT_TEST_TARGET CONTAINER_KEY CONTAINER_ABS DERIVED CONTAINER_PATH

# render a template: fill {{PLACEHOLDERS}} from the exported variables
render() {
  python3 - "$1" "$2" <<'PY'
import os, re, sys
src, dst = sys.argv[1], sys.argv[2]
values = {
    "APP_NAME": os.environ["APP_NAME_DISPLAY"],
    "XCODE_VERSION": os.environ["XCODE_VERSION"], "SCHEME": os.environ["SCHEME"],
    "BUNDLE_ID": os.environ["BUNDLE_ID"], "DEPLOYMENT_TARGET": os.environ["DEPLOYMENT_TARGET"],
    "SIM_NAME": os.environ["SIM_NAME"], "SHOT_SIMS": os.environ["SHOT_SIMS"].replace(";", ", "),
    "UNIT_TEST_TARGET": os.environ["UNIT_TEST_TARGET"] or "none yet",
    "CONTAINER_KEY": os.environ["CONTAINER_KEY"], "CONTAINER_ABS": os.environ["CONTAINER_ABS"],
    "CONTAINER": os.environ["CONTAINER_PATH"], "DERIVED": os.environ["DERIVED"],
}
text = open(src).read()
text = re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: values.get(m.group(1), m.group(0)), text)
open(dst, "w").write(text)
PY
}

# put <src> at <dest> (filled when the 3rd arg is "fill"). Identical files are skipped; a different
# existing file is kept and the new version goes to <dest>.kit-new, unless --force.
place() {
  local src="$1" dest="$2" mode="${3:-copy}" target="$2" tmp=""
  mkdir -p "$(dirname "$dest")"
  if [ "$mode" = "fill" ]; then
    tmp="$(mktemp)"
    render "$src" "$tmp"
    src="$tmp"
  fi
  if [ -e "$dest" ] && cmp -s "$src" "$dest"; then
    [ -n "$tmp" ] && rm -f "$tmp"
    return 0
  fi
  if [ -e "$dest" ] && [ "$FORCE" -ne 1 ]; then
    target="$dest.kit-new"
  fi
  cp "$src" "$target"
  [ -n "$tmp" ] && rm -f "$tmp"
  if [ "$target" != "$dest" ]; then
    echo "  ! ${dest#"$PROJ_DIR"/} exists and differs - wrote ${target#"$PROJ_DIR"/} (merge by hand, or rerun with --force)"
  fi
  return 0
}

# merge the permission template into .claude/settings.json: lists are unioned, existing keys win.
# defaultMode (acceptEdits) is only set in --private mode, so a shared file doesn't change teammates' mode.
merge_settings() {
  python3 - "$1" "$2" "$PRIVATE" <<'PY'
import json, os, sys
src, dest, private = sys.argv[1], sys.argv[2], sys.argv[3] == "1"
new = json.load(open(src))
cur = json.load(open(dest)) if os.path.exists(dest) else {}
before = json.dumps(cur, sort_keys=True)
perms = cur.setdefault("permissions", {})
for key in ("allow", "ask", "deny"):
    merged = list(perms.get(key, []))
    merged += [rule for rule in new["permissions"].get(key, []) if rule not in merged]
    perms[key] = merged
if private:
    perms.setdefault("defaultMode", "acceptEdits")
for key, value in new.items():
    if key != "permissions":
        cur.setdefault(key, value)
os.makedirs(os.path.dirname(dest), exist_ok=True)
with open(dest, "w") as handle:
    json.dump(cur, handle, indent=2)
    handle.write("\n")
print("updated" if json.dumps(cur, sort_keys=True) != before else "unchanged")
PY
}

place "$TEMPLATES/CLAUDE.md" "$PROJ_DIR/CLAUDE.md" fill
say ".claude/settings.json permissions: $(merge_settings "$TEMPLATES/claude-settings.json" "$PROJ_DIR/.claude/settings.json")"
[ -f "$SKILLS_ROOT/ios-orchestrator/templates/agents/test-writer.md" ] && \
  place "$SKILLS_ROOT/ios-orchestrator/templates/agents/test-writer.md" "$PROJ_DIR/.claude/agents/test-writer.md"
[ -f "$SKILLS_ROOT/ios-sim-verify/templates/agents/ui-verifier.md" ] && \
  place "$SKILLS_ROOT/ios-sim-verify/templates/agents/ui-verifier.md" "$PROJ_DIR/.claude/agents/ui-verifier.md"
place "$TEMPLATES/mobilebuildmcp-config.yaml" "$PROJ_DIR/.mobilebuildmcp/config.yaml" fill

for f in "$SKILLS_ROOT"/ios-sim-verify/scripts/*.sh "$SKILLS_ROOT"/ios-figma-snapshot/scripts/figma_snapshot.py \
         "$SKILLS_ROOT"/ios-localization/scripts/*; do
  [ -f "$f" ] && place "$f" "$PROJ_DIR/scripts/$(basename "$f")"
done
chmod +x "$PROJ_DIR"/scripts/*.sh "$PROJ_DIR"/scripts/*.py 2>/dev/null || true

# .mcp.json - MobileBuildMCP (global binary if installed, else npx), Xcode's own MCP, Figma (reserve)
if command -v mobilebuildmcp >/dev/null 2>&1; then MBM="global"; else MBM="npx"; fi
MCP_TMP="$(mktemp)"
python3 - "$MBM" "$MCP_TMP" <<'PY'
import json, sys
mode, out = sys.argv[1], sys.argv[2]
mbm = {"type": "stdio", "command": "mobilebuildmcp", "args": ["mcp"]} if mode == "global" else \
      {"type": "stdio", "command": "npx", "args": ["-y", "mobilebuildmcp@latest", "mcp"]}
cfg = {"mcpServers": {
    "MobileBuildMCP": mbm,
    "xcode": {"type": "stdio", "command": "xcrun", "args": ["mcpbridge"]},
    "figma": {"type": "http", "url": "https://mcp.figma.com/mcp"},
}}
json.dump(cfg, open(out, "w"), indent=2)
open(out, "a").write("\n")
PY
place "$MCP_TMP" "$PROJ_DIR/.mcp.json"
rm -f "$MCP_TMP"

# .kit.env - facts the scripts read (machine-specific: git-ignored)
KIT_TMP="$(mktemp)"
{
  echo "# Written by ios-project-setup/scripts/bootstrap.sh - read by scripts/*.sh. Machine-specific; re-run bootstrap to refresh."
  if [ -n "$WORKSPACE" ]; then echo "WORKSPACE=\"$WORKSPACE\""; else echo "PROJECT=\"$PROJECT\""; fi
  echo "SCHEME=\"$SCHEME\""
  echo "BUNDLE_ID=\"$BUNDLE_ID\""
  echo "APP_NAME=\"$APP_NAME\""
  echo "UNIT_TEST_TARGET=\"$UNIT_TEST_TARGET\""
  echo "SIM_NAME=\"$SIM_NAME\""
  echo "SHOT_SIMS=\"$SHOT_SIMS\""
  echo "DERIVED=\"$DERIVED\""
} > "$KIT_TMP"
FORCE_SAVE=$FORCE; FORCE=1; place "$KIT_TMP" "$PROJ_DIR/.kit.env"; FORCE=$FORCE_SAVE
rm -f "$KIT_TMP"

# DEBUG launch router into the app's source folder (synchronised folders pick it up). Fresh projects only,
# unless --debug-launch: in an existing app the team decides where debug tooling lives.
APP_SRC=""
for candidate in "$TARGET_NAME" "$PRODUCT_NAME" "$SCHEME"; do
  if [ -n "$candidate" ] && [ -d "$PROJ_DIR/$candidate" ]; then APP_SRC="$PROJ_DIR/$candidate"; break; fi
done
if [ -n "$APP_SRC" ] && { [ "$FRESH" -eq 1 ] || [ "$DEBUG_LAUNCH" -eq 1 ]; } && ! grep -rqs "enum DebugLaunch" "$APP_SRC"; then
  place "$SKILLS_ROOT/ios-sim-verify/templates/DebugLaunch.swift" "$APP_SRC/Debug/DebugLaunch.swift"
  say "Added ${APP_SRC#"$PROJ_DIR"/}/Debug/DebugLaunch.swift (wire it into the App - see the comment at the bottom)"
elif [ "$FRESH" -eq 0 ] && [ "$DEBUG_LAUNCH" -eq 0 ]; then
  say "Existing project: DebugLaunch not added (rerun with --debug-launch to add the -screen/-mock router)"
fi

# ---------------------------------------------------------------- 6. skills into .claude/skills
case "$SKILLS_MODE" in
  link) "$SKILLS_ROOT/install.sh" "$PROJ_DIR" | sed 's/^/  /' ;;
  copy) "$SKILLS_ROOT/install.sh" --copy "$PROJ_DIR" | sed 's/^/  /' ;;
  none) say "Skills not installed into the project (--skills none); keep them in ~/.claude/skills" ;;
esac

# ---------------------------------------------------------------- 7. git
if [ ! -d "$PROJ_DIR/.git" ]; then
  git -C "$PROJ_DIR" init -q
  say "git init"
fi
touch "$PROJ_DIR/.gitignore"
IGNORE=(".DS_Store" "xcuserdata/" "build/" "DerivedData/" "artifacts/" "*.xcresult" ".env" ".kit.env" "*.kit-new"
        ".mobilebuildmcp/" ".claude/settings.local.json")
[ "$SKILLS_MODE" = "link" ] && IGNORE+=(".claude/skills/")
for line in "${IGNORE[@]}"; do
  grep -qxF "$line" "$PROJ_DIR/.gitignore" || echo "$line" >> "$PROJ_DIR/.gitignore"
done
if [ "$PRIVATE" -eq 1 ]; then
  EXCLUDE="$PROJ_DIR/.git/info/exclude"
  mkdir -p "$(dirname "$EXCLUDE")"
  touch "$EXCLUDE"
  for line in "CLAUDE.md" ".claude/" ".mcp.json" ".mobilebuildmcp/" "scripts/" "design/" ".agents/"; do
    grep -qxF "$line" "$EXCLUDE" || echo "$line" >> "$EXCLUDE"
  done
  say "Private mode: agent tooling and design/ stay local (.git/info/exclude)."
fi

# ---------------------------------------------------------------- 8. agent workflow
if [ "$MINIMAL" -eq 0 ] && [ -f "$SKILLS_ROOT/ios-orchestrator/scripts/orchestrate.py" ]; then
  say "Agent workflow (ios-orchestrator setup):"
  SHARED_FLAG=""
  [ "$PRIVATE" -eq 0 ] && SHARED_FLAG="--shared"
  (cd "$PROJ_DIR" && python3 "$SKILLS_ROOT/ios-orchestrator/scripts/orchestrate.py" setup $SHARED_FLAG 2>&1 \
    | grep -vE '^\s*$' | sed 's/^/  /') || say "orchestrator setup reported a problem - run it again by hand"
fi

if [ "$FRESH" -eq 1 ]; then
  git -C "$PROJ_DIR" add -A
  if git -C "$PROJ_DIR" commit -q -m "chore: initial Xcode project and agent setup"; then
    say "initial commit created"
  else
    say "initial commit skipped - set git user.name / user.email, then commit"
  fi
fi

# ---------------------------------------------------------------- 9. next steps
if [ "$FRESH" -eq 0 ] && [ "$PRIVATE" -eq 0 ]; then
  cat <<EOF

Review and commit the shared setup (nothing was committed in an existing repo):
  git add CLAUDE.md .claude/settings.json .claude/agents .mcp.json scripts .agents/config.json .agents/learnings.md .agents/bin .gitignore
  Merge any *.kit-new files by hand first (your own versions were kept).
EOF
fi
cat <<EOF

Ready. Next:
  1. Design (≤3 Figma calls):   python3 scripts/figma_snapshot.py "<figma url>"
  2. Structure (new app):       skill ios-architecture  (scaffold.py project ...)
  3. Start Claude:              claude   - approve the project MCP servers once (/mcp: MobileBuildMCP, xcode, figma)
     Then e.g. "Orchestrate PROJ-123", "build the settings screen", "review my changes".
  4. Teammates: clone, then run this same bootstrap (it rewrites only the machine-specific files).
EOF
