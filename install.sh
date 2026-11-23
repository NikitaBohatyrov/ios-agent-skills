#!/usr/bin/env bash
# Install the skills in this folder for Claude Code (or any agent that reads SKILL.md folders).
#
#   ./install.sh                     symlink every skill into ~/.claude/skills (all projects)
#   ./install.sh ~/Code/MyApp        symlink into ~/Code/MyApp/.claude/skills (one project)
#   ./install.sh --copy ~/Code/MyApp copy instead of symlink, to commit the skills with the project
#   ./install.sh --only a,b [path]   install only the named skills (comma-separated, see --list)
#   ./install.sh --uninstall [path]  remove skills previously installed from this folder
#   ./install.sh --list              show the skills in this folder
#
# Symlinks keep every project on the latest version: edit a skill here once, every project sees it.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE="link"
ACTION="install"
PROJECT=""
ONLY=""

usage() { sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --copy) MODE="copy" ;;
    --uninstall) ACTION="uninstall" ;;
    --list) ACTION="list" ;;
    --only) ONLY="${2:-}"; [[ -n "$ONLY" ]] || { echo "--only needs skill names, e.g. --only ios-architecture,swiftui-pro" >&2; exit 2; }; shift ;;
    --only=*) ONLY="${1#--only=}" ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    *) PROJECT="$1" ;;
  esac
  shift
done

skills=()
for dir in "$ROOT"/*/; do
  name="$(basename "$dir")"
  [[ "$name" == _* ]] && continue          # _template and other internal folders
  [[ -f "$dir/SKILL.md" ]] || continue
  skills+=("$name")
done

if [[ ${#skills[@]} -eq 0 ]]; then
  echo "No skills found in $ROOT" >&2
  exit 1
fi

if [[ -n "$ONLY" ]]; then
  wanted=()
  IFS=',' read -r -a requested <<< "$ONLY"
  for want in "${requested[@]}"; do
    want="$(printf '%s' "$want" | tr -d '[:space:]')"
    [[ -n "$want" ]] || continue
    found=0
    for name in "${skills[@]}"; do
      [[ "$name" == "$want" ]] && found=1
    done
    if [[ $found -eq 0 ]]; then
      echo "Unknown skill: $want (run ./install.sh --list)" >&2
      exit 2
    fi
    wanted+=("$want")
  done
  if [[ ${#wanted[@]} -eq 0 ]]; then
    echo "--only: no skill names given" >&2
    exit 2
  fi
  skills=("${wanted[@]}")
fi

if [[ "$ACTION" == "list" ]]; then
  for name in "${skills[@]}"; do
    description="$(grep -m1 '^description:' "$ROOT/$name/SKILL.md" | cut -c14- | cut -c1-110)"
    printf '%-22s %s...\n' "$name" "$description"
  done
  exit 0
fi

if [[ -n "$PROJECT" ]]; then
  [[ -d "$PROJECT" ]] || { echo "Project folder not found: $PROJECT" >&2; exit 1; }
  DEST="$(cd "$PROJECT" && pwd)/.claude/skills"
else
  DEST="$HOME/.claude/skills"
fi

for name in "${skills[@]}"; do
  target="$DEST/$name"
  source="$ROOT/$name"

  if [[ "$ACTION" == "uninstall" ]]; then
    if [[ -L "$target" && "$(readlink "$target")" == "$source" ]]; then
      rm "$target" && echo "removed  $target"
    elif [[ -d "$target" && -f "$target/SKILL.md" && ! -L "$target" ]]; then
      echo "skipped  $target (a copied folder; delete it yourself if you meant to)"
    fi
    continue
  fi

  mkdir -p "$DEST"
  if [[ -L "$target" ]]; then
    rm "$target"                               # refresh an old symlink
  elif [[ -e "$target" ]]; then
    if [[ "$MODE" == "copy" ]]; then
      rm -rf "$target"                         # replace a previous copy with the current version
    else
      echo "skipped  $target already exists and is not a symlink (use --copy to overwrite it)" >&2
      continue
    fi
  fi

  if [[ "$MODE" == "copy" ]]; then
    cp -R "$source" "$target"
    echo "copied   $name -> $target"
  else
    ln -s "$source" "$target"
    echo "linked   $name -> $target"
  fi
done
