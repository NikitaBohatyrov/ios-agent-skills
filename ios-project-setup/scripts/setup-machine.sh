#!/usr/bin/env bash
# One-time Mac prep for agentic iOS work. Safe to re-run (new Mac, new Xcode, onboarding a teammate).
#
#   setup-machine.sh            check everything, install what's missing (Homebrew)
#   setup-machine.sh --check    check only, install nothing
#
# Checks/installs: Xcode + command line tools, an iOS simulator runtime, xcbeautify,
# MobileBuildMCP (formerly XcodeBuildMCP), Node (for npx), Claude Code, Figma token.
# Pre-boots a simulator so the first build/run of the day is fast.
set -uo pipefail

CHECK_ONLY=0
[ "${1:-}" = "--check" ] && CHECK_ONLY=1

ok()   { printf '  \033[32m✓\033[0m %s\n' "$*"; }
warn() { printf '  \033[33m!\033[0m %s\n' "$*"; }
bad()  { printf '  \033[31m✗\033[0m %s\n' "$*"; }
step() { printf '\n\033[1m%s\033[0m\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }

brew_install() { # brew_install <formula> [tap]
  if [ "$CHECK_ONLY" -eq 1 ]; then warn "missing $1 (run without --check to install)"; return 1; fi
  if ! have brew; then bad "Homebrew not installed - see https://brew.sh, then rerun"; return 1; fi
  [ -n "${2:-}" ] && brew tap "$2" >/dev/null
  brew install "$1" >/dev/null && ok "installed $1"
}

step "Xcode"
if XC_PATH="$(xcode-select -p 2>/dev/null)"; then
  XC_VER="$(xcodebuild -version 2>/dev/null | head -n 1)"
  ok "$XC_VER at $XC_PATH"
  case "$XC_PATH" in
    *[Bb]eta*) warn "Active Xcode is a BETA. For work you will ship or share, prefer the release Xcode:
       sudo xcode-select -s /Applications/Xcode.app/Contents/Developer" ;;
  esac
  if ! xcodebuild -checkFirstLaunchStatus >/dev/null 2>&1; then
    warn "First-launch tasks pending: sudo xcodebuild -runFirstLaunch (and accept the licence)"
  fi
else
  bad "No Xcode selected: install Xcode, then sudo xcode-select -s /Applications/Xcode.app/Contents/Developer"
fi

step "iOS Simulator"
RUNTIME="$(xcrun simctl list runtimes available 2>/dev/null | grep -E '^iOS' | tail -n 1)"
if [ -n "$RUNTIME" ]; then ok "runtime: $RUNTIME"; else bad "no iOS runtime: xcodebuild -downloadPlatform iOS"; fi
SIM="$(xcrun simctl list devices available 2>/dev/null | grep -E '^ +iPhone 17 Pro \(' | tail -n 1)"
[ -z "$SIM" ] && SIM="$(xcrun simctl list devices available 2>/dev/null | grep -E '^ +iPhone' | tail -n 1)"
if [ -n "$SIM" ]; then
  UDID="$(echo "$SIM" | sed -E 's/.*\(([0-9A-F-]{36})\).*/\1/')"
  NAME="$(echo "$SIM" | sed -E 's/^ +//; s/ \([0-9A-F-]{36}\).*//')"
  if [ "$CHECK_ONLY" -eq 0 ]; then
    xcrun simctl bootstatus "$UDID" -b >/dev/null 2>&1 && ok "booted $NAME (stays warm for the first run)"
  else
    ok "simulator available: $NAME"
  fi
fi

step "Command line tools"
if have xcbeautify; then ok "xcbeautify $(xcbeautify --version 2>/dev/null)"; else brew_install xcbeautify; fi
if have mobilebuildmcp; then
  ok "mobilebuildmcp $(mobilebuildmcp --version 2>/dev/null | head -n 1)"
elif have xcodebuildmcp; then
  warn "old xcodebuildmcp found - it was renamed to MobileBuildMCP; installing the new one"
  brew_install mobilebuildmcp getsentry/xcodebuildmcp || { have npm && [ "$CHECK_ONLY" -eq 0 ] && npm install -g mobilebuildmcp@latest >/dev/null && ok "installed mobilebuildmcp via npm"; }
else
  brew_install mobilebuildmcp getsentry/xcodebuildmcp || { have npm && [ "$CHECK_ONLY" -eq 0 ] && npm install -g mobilebuildmcp@latest >/dev/null && ok "installed mobilebuildmcp via npm"; }
fi
if have node; then ok "node $(node --version)"; else warn "node missing (only needed if MobileBuildMCP runs via npx): brew install node"; fi
if have python3; then ok "$(python3 --version)"; else bad "python3 missing: xcode-select --install"; fi
if have git; then ok "$(git --version)"; else bad "git missing: xcode-select --install"; fi
if [ -z "$(git config --global user.email 2>/dev/null)" ]; then warn "git user.email not set - commits will fail: git config --global user.email you@example.com"; fi

step "Claude Code"
if have claude; then
  ok "claude $(claude --version 2>/dev/null | head -n 1)"
  echo "    Tip: 'claude --permission-mode auto' (if your version has auto mode) = fewest approval prompts."
else
  bad "Claude Code CLI not found - install it from https://claude.com/claude-code and log in once"
fi

step "Figma token (REST API)"
TOKEN="${FIGMA_TOKEN:-}"
[ -z "$TOKEN" ] && [ -f "$HOME/.figma_token" ] && TOKEN="$(head -n 1 "$HOME/.figma_token" | sed 's/^FIGMA_TOKEN=//')"
if [ -n "$TOKEN" ]; then
  # /v1/me is a Tier-3 call: it does not touch the ~20/month Tier-1 budget.
  RESP="$(printf 'X-Figma-Token: %s' "$TOKEN" | curl -sS -H @- https://api.figma.com/v1/me 2>/dev/null)"
  case "$RESP" in
    *'"handle"'*) ok "token works ($(printf '%s' "$RESP" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("handle") or d.get("email"))' 2>/dev/null))" ;;
    *) warn "token check failed: ${RESP:0:160} (needs scope current_user:read for this check; file_content:read for snapshots)" ;;
  esac
else
  warn "no token. Figma > Settings > Security > Personal access tokens (scopes: file_content:read, current_user:read), then:
       printf '%s' 'figd_...' > ~/.figma_token && chmod 600 ~/.figma_token"
fi

step "Manual one-time steps"
cat <<'EOF'
  1. Xcode > Settings > Intelligence > Model Context Protocol: turn on "Xcode Tools" (for the 'xcode' MCP server:
     SwiftUI preview renders + Apple docs search). Xcode asks "Allow ... to access Xcode?" on first use - allow it.
  2. Try the kit once on a throwaway project: bootstrap.sh -> claude -> approve the MCP servers and prompts once.
     Use a small Figma file of your own (calls on your drafts don't use a company file's allowance).
  3. Optional Figma MCP (reserve, ~20 calls/month on free seats): inside claude run /mcp -> figma -> authenticate.
EOF
