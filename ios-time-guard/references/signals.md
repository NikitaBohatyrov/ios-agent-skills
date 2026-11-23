# Signals, detection and tuning

## How it works

- `install-hooks` registers four hooks (`PreToolUse`, `PostToolUse`, `Stop`, `SubagentStop`, matcher `*`). Each one runs `timeguard.py hook <event>` behind a shell check for `.agents/time/active`, so sessions without a timer don't even start Python.
- `start` creates a timer in `<main checkout>/.agents/time/timers/<id>.json` and writes the `active` marker in the main checkout and the current worktree.
- The `PostToolUse` hook for that same `start` Bash call binds the caller to the timer. The key is `agent_id` inside a subagent, else `session_id`. Every later tool call from that agent updates the timer. Other agents and sessions are unaffected.
- `PreToolUse` records start times (for durations) and denies tools in enforce mode. `PostToolUse` detects signals and returns `additionalContext`, which the agent sees right after the tool result. `Stop`/`SubagentStop` blocks once if the run overran without a report.
- State is shared by all worktrees of the repo, because `.agents/` resolves through `.git` to the main checkout. That way the orchestrator sees every agent from one place.

## Signals

| Kind | Config key (default) | Detection | Escalates to "stuck" when |
|---|---|---|---|
| `reread` | `reread_limit` (3) | `Read` of the same `file_path@offset` N times with no `Edit`/`Write` to that file in between | Count reaches limit + 3 |
| `search-repeat` | `search_repeat_limit` (3) | Same `Grep`/`Glob` pattern and path | Never (it's a hint) |
| `same-error` | `same_error_limit` (2) | First `error:` / `** BUILD FAILED **` / `recorded an issue` line in a build or test command's output, compared with the previous build/test | Count > limit |
| `slow-build` | `slow_build_seconds` (150) | Duration between pre and post of a build command or MCP build tool | Never (it's a hint) |
| `slow-test` | `slow_test_seconds` (240) | Same, for test commands | Never |
| `slow-command` | `slow_command_seconds` (120) | Any other Bash command | Never |
| `no-progress` | `no_edit_minutes` (12), `no_edit_calls` (30) | No edits for N minutes (with ≥ 8 calls), or N calls with no edit. Skipped in phases named recon, explore, plan, review or research | Second warning in a row |
| `phase-over` | per phase `--budget` | Phase elapsed > its budget | Never |
| `over-budget` | `--budget`, `grace` (0.15) | Elapsed > budget (+ extensions) | Enforced after the grace period |

Build commands: `xcodebuild` (without `test`), `swift build`, `scripts/build.sh`, `scripts/run.sh`, `tuist build|generate`, MCP `build_sim`/`build_run_sim`/`build_device`, `bazel build`. Test commands: `xcodebuild … test`, `swift test`, `scripts/test.sh`, `headless.py test`, `fastlane … test`, MCP `test_sim`/`test_device`, `bazel test`.

`stuck_signals_to_escalate` (3): when this many escalated signals have fired, the timer turns `enforced` (enforce mode) or `stuck` (coach mode), and the agent is told to report and return.

## Config

`.agents/config.json`:

```json
{
  "time_guard": {
    "budget_minutes": 45,
    "warn_at": [0.5, 0.75, 0.9],
    "grace": 0.15,
    "mode": "enforce",
    "reread_limit": 3,
    "search_repeat_limit": 3,
    "same_error_limit": 2,
    "no_edit_minutes": 12,
    "no_edit_calls": 30,
    "slow_build_seconds": 150,
    "slow_test_seconds": 240,
    "slow_command_seconds": 120,
    "stuck_signals_to_escalate": 3
  }
}
```

### Tuning by project

- **Big app, slow clean builds (5–10 min):** raise `slow_build_seconds` to the incremental-build p90 (`grep` the durations out of `timeguard.py report` facts after a few runs). Keep the signal for builds slower than normal, not for every build.
- **Headless core in place:** lower `slow_test_seconds` to 60. A slow test run then means someone ran the simulator suite when `swift test` would have done.
- **Research-heavy tasks:** name the phase `research` so no-progress stays quiet, and give the phase its own budget.

## Enforcement allow-list

While a timer is `enforced`, `PreToolUse` lets these through and denies everything else with instructions:

- `Bash` commands matching `timeguard.py` or `git add|commit|status|diff|log|stash|rev-parse|branch`
- `Read`/`Edit`/`Write` of the agent's report (`*.time.md`) or notes file
- Task-list updates

That's enough to save work and explain, and nothing else.

## Live probe (after installing)

`selftest` simulates hook payloads. To see the real thing, open a new Claude Code session in the project and ask:

> Run `python3 .agents/bin/timeguard.py start --agent probe --task probe --budget 10m --mode coach`, then read README.md three times, then run `timeguard.py status` and tell me whether you saw a "Time guard:" message.

Then `timeguard.py finish --agent probe`. If no message appears, check `.agents/time/hook-errors.log`, check that the session started after `install-hooks`, and that the hook entries exist in the settings file.
