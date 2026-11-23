# What bootstrap writes

| Path | From | Read by | Team mode |
|---|---|---|---|
| `CLAUDE.md` | `templates/CLAUDE.md` (facts filled in) | Claude Code, every session | commit |
| `.claude/settings.json` | `templates/claude-settings.json`, **merged** | Claude Code permissions; time-guard hooks (added by orchestrator setup) | commit |
| `.claude/agents/test-writer.md` | `ios-orchestrator/templates/agents/` | subagent that writes tests in parallel | commit |
| `.claude/agents/ui-verifier.md` | `ios-sim-verify/templates/agents/` | read-only subagent that compares a screen with its design | commit |
| `.claude/agents/ios-implementer.md`, `ios-reviewer.md` | orchestrator setup | `ios-orchestrator`, `ios-review-loop` | commit |
| `.mcp.json` | generated | MobileBuildMCP, Xcode MCP (`xcrun mcpbridge`), Figma MCP (reserve) | commit |
| `.mobilebuildmcp/config.yaml` | `templates/mobilebuildmcp-config.yaml` | MobileBuildMCP session defaults (absolute paths) | ignore |
| `.kit.env` | generated | `scripts/*.sh` (`ios-sim-verify`), `l10n_matrix.sh` | ignore |
| `scripts/build.sh`, `run.sh`, `test.sh`, `shots.sh`, `common.sh` | `ios-sim-verify/scripts/` | agents, `gate.py` (detected automatically) | commit |
| `scripts/figma_snapshot.py` | `ios-figma-snapshot/scripts/` | design import | commit |
| `scripts/l10n*.{py,sh}` | `ios-localization/scripts/` | localisation lint and matrix | commit |
| `<App>/Debug/DebugLaunch.swift` | `ios-sim-verify/templates/` | `-screen Name -mock YES` launches | commit (new projects, or `--debug-launch`) |
| `.claude/skills/*` | `install.sh` | skill loading | ignore (link) / commit (`--skills copy`) |
| `.agents/config.json`, `.agents/learnings.md` | orchestrator setup | gate, orchestrator, time guard | commit |
| `.agents/bin/timeguard.py` | time-guard install | hooks | commit (team mode) |
| `.agents/runs/`, `.agents/time/`, `.agents/logs/`, `.claude/worktrees/` | created at run time | orchestrator, time guard, gate | ignore |
| `.gitignore` entries | bootstrap + orchestrator setup | git | commit |

## Re-running

Bootstrap is idempotent:

- Identical files are skipped.
- Differing files you own are kept, and the template goes to `<file>.kit-new`. Use `--force` to overwrite instead.
- `.kit.env` is always rewritten (it's derived).
- `.claude/settings.json` is merged: permission lists are unioned, and keys you set are kept.

Run it again after changing the scheme, renaming the app, upgrading Xcode, or when a teammate clones the repo.

## Existing projects

- Workspaces (CocoaPods, multiple projects) are detected before plain projects.
- If several schemes exist, bootstrap picks the one named like the container, else the first. Fix `SCHEME` by re-running after sharing the right scheme in Xcode, or edit `.kit.env` (it is machine-local).
- Non-synchronised groups: new files such as `DebugLaunch.swift` must be added to the target in Xcode. Bootstrap never edits `project.pbxproj`.
- Large apps: set `commands.build` and `commands.test` in `.agents/config.json` to the team's usual invocations (e.g. a `-testPlan`), so the gate and agents use them.
