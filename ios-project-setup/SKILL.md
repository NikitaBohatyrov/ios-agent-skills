---
name: ios-project-setup
description: Make a Mac and an iOS project agent-ready - check or install Xcode, a simulator, xcbeautify and MobileBuildMCP, detect the scheme and targets, write CLAUDE.md, permissions, MCP config, .kit.env and build/test scripts, and set up the agent workflow. Use for a new Mac, a new or existing project, a fresh clone, or when .kit.env is missing. Code structure belongs to ios-architecture.
argument-hint: "[machine | project <dir> | check]"
---

# Project setup (Xcode 26+, iOS 26+)

**One command per Mac, one command per project, and every other skill finds what it needs.**

The other skills assume a few things exist: a fast, trimmed build/test/run path (`scripts/`, MobileBuildMCP), project facts (`.kit.env`), a way to open any screen directly (`DebugLaunch`), permissions that don't interrupt agents, and the agent workflow config (`.agents/`). This skill creates all of it, idempotently, for a brand-new app or a ten-year-old one.

## Workflow

1. **Mac, once** (new Mac, new Xcode, new teammate):
   ```bash
   <skills>/ios-project-setup/scripts/setup-machine.sh            # check + install what's missing (Homebrew)
   <skills>/ios-project-setup/scripts/setup-machine.sh --check    # report only
   ```
   It checks Xcode (and warns about a beta), the iOS runtime, xcbeautify, MobileBuildMCP, node, python3, git identity, Claude Code and the Figma token. It pre-boots a simulator, then lists the manual one-time steps (Xcode MCP toggle, Figma MCP auth).
2. **Project, once per clone:**
   ```bash
   <skills>/ios-project-setup/scripts/bootstrap.sh <project dir>             # team mode
   <skills>/ios-project-setup/scripts/bootstrap.sh <project dir> --private   # nothing committed (personal or throwaway)
   ```
   It detects the container, scheme, unit-test target, bundle id, deployment target and the best simulators. Then it writes the kit (`references/what-bootstrap-writes.md`), links the skills, and runs `orchestrate.py setup` (agent definitions, `.agents/config.json`, time-guard hooks, gate detection). A new repo gets an initial commit. An existing repo gets nothing committed, and the script prints what to review.
3. **Merge leftovers.** Wherever the project already had its own `CLAUDE.md`, `.mcp.json` or scripts, bootstrap kept them and wrote `*.kit-new` next to them. Merge by hand and delete the `.kit-new` files. `.claude/settings.json` is merged automatically (permission lists are unioned, and existing keys win).
4. **Fill the gaps the gate reports.** `gate.py detect` (printed at the end) shows *skip* where no build, test or lint command was found. Set those in `.agents/config.json` (`ios-review-loop` → `references/tooling.md`).
5. **Existing apps only:** wire `DebugLaunch` if you want `-screen Name -mock YES` launches (`--debug-launch`, then follow the comment at the bottom of the file). New apps get it automatically.
6. **Commit** the shared files (team mode), then start Claude and approve the project MCP servers once.

## Modes

| | Team (default) | `--private` |
|---|---|---|
| Who it's for | A shared repo: teammates get the same agent setup | Personal experiments, throwaway prototypes, repos you don't own |
| Committed | `CLAUDE.md`, `.claude/settings.json`, `.claude/agents/`, `.mcp.json`, `scripts/`, `.agents/config.json`, `.agents/learnings.md`, `.agents/bin/` | nothing (all via `.git/info/exclude`) |
| Always git-ignored | `.kit.env`, `.mobilebuildmcp/`, `.claude/settings.local.json`, `.agents/runs/`, `.agents/time/`, linked `.claude/skills/` | same, plus all tooling |
| Time-guard hooks | `.claude/settings.json` (shared; inert until an agent starts a timer) | `.claude/settings.local.json` |
| Default permission mode | unchanged | `acceptEdits` |

Skills: `--skills link` (default) symlinks this skills folder into `.claude/skills/` (git-ignored; each developer links their own). `--skills copy` vendors copies to commit with the project. `--skills none` relies on `~/.claude/skills`.

## Rules

1. **Re-run instead of hand-editing generated facts.** `.kit.env` and `.mobilebuildmcp/config.yaml` hold absolute paths and the chosen simulators. *Why:* they're machine-specific. Bootstrap rewrites them, and they're git-ignored so teammates don't inherit your paths.
2. **Never overwrite the team's files.** Differences go to `*.kit-new`. *Why:* an existing `CLAUDE.md` or scripts folder carries decisions bootstrap can't know about.
3. **Don't touch the Xcode project file.** Bootstrap writes into synchronised folders only, and tells you when a manual Xcode step is needed. *Why:* a hand-edited `project.pbxproj` is the fastest way to a project nobody can open.
4. **No secrets in the kit.** The Figma token lives in `~/.figma_token` or `FIGMA_TOKEN`, never in the repo, and the permissions deny reading `.env`. *Why:* team mode commits the kit.
5. **Setup is not a feature.** Commit it on its own (`chore: agent setup`). *Why:* reviewers can skim it, and it's easy to revert.

## Output

Report: the detected facts (container, scheme, test target, bundle id, iOS target, simulators), the mode, files written vs `*.kit-new` left to merge, the gate's *skip* lines that need commands, and the manual steps left (MCP approval, Xcode MCP toggle, DebugLaunch wiring).

## Files

| Need | Read |
|---|---|
| Every file bootstrap writes, who reads it, commit or ignore | `references/what-bootstrap-writes.md` |
| Mac checks and installs | `scripts/setup-machine.sh` |
| Project kit | `scripts/bootstrap.sh` |
| Templates it fills | `templates/CLAUDE.md`, `templates/claude-settings.json`, `templates/mobilebuildmcp-config.yaml` |
