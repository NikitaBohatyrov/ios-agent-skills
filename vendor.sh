#!/usr/bin/env bash
# Refresh the third-party skills in this folder from their upstream repos.
#
#   ./vendor.sh            update every vendored skill listed below
#   ./vendor.sh --list     show what is vendored and from where
#
# Copies SKILL.md, references/ and LICENSE only (no plugin manifests, icons or Codex files).
# Review the diff afterwards (e.g. `git diff` if this folder is a repo) before relying on an update.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# local folder | git repo | path of the skill inside the repo
VENDORED="
swiftui-pro|https://github.com/twostraws/SwiftUI-Agent-Skill.git|swiftui-pro
swift-concurrency-pro|https://github.com/twostraws/Swift-Concurrency-Agent-Skill.git|swift-concurrency-pro
swift-testing-pro|https://github.com/twostraws/Swift-Testing-Agent-Skill.git|swift-testing-pro
swiftui-liquid-glass|https://github.com/Dimillian/Skills.git|swiftui-liquid-glass
"

if [ "${1:-}" = "--list" ]; then
  echo "$VENDORED" | sed '/^$/d' | awk -F'|' '{ printf "%-24s %s (%s)\n", $1, $2, $3 }'
  exit 0
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "$VENDORED" | sed '/^$/d' | while IFS='|' read -r name repo path; do
  dir="$TMP/$(basename "$repo" .git)"
  if [ ! -d "$dir" ]; then
    git clone -q --depth 1 "$repo" "$dir"
  fi
  src="$dir/$path"
  dst="$ROOT/$name"
  [ -f "$src/SKILL.md" ] || { echo "skip $name: $path/SKILL.md not found upstream" >&2; continue; }
  mkdir -p "$dst"
  cp "$src/SKILL.md" "$dst/SKILL.md"
  if [ -d "$src/references" ]; then
    mkdir -p "$dst/references"
    cp -R "$src/references/." "$dst/references/"
  fi
  [ -f "$dir/LICENSE" ] && cp "$dir/LICENSE" "$dst/LICENSE"
  echo "updated $name <- $(basename "$repo" .git)@$(git -C "$dir" rev-parse --short HEAD)"
done
echo "Done. Update the commit column in THIRD_PARTY.md if you keep it."
