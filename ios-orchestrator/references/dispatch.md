# Dispatch, monitoring, review handoff and merging

## In-session subagents (default)

One message, one `Agent` call per stream in the wave, so they run concurrently:

```
Agent(subagent_type: "ios-implementer", isolation: "worktree", run_in_background: true,
      description: "Implement history stream", prompt: <contents of prompts/history.md>)
Agent(subagent_type: "ios-implementer", isolation: "worktree", run_in_background: true,
      description: "Implement reorder stream", prompt: <contents of prompts/reorder.md>)
```

Then `orchestrate.py mark <run> <stream> --status running` for each.

- The worktree is temporary. A subagent worktree may branch from the default branch, so each prompt starts by pinning `{{BASE_SHA}}` onto `agent/<run>/<stream>`, and the report names the worktree path and branch. Record them with `mark … --branch … --worktree …`.
- Background agents notify you when they finish. Don't poll and don't sleep. Use the wait for prompt or context work on the next wave.
- Anything only in the main checkout's working tree is invisible to worktrees. **Commit** `context.md`-referenced code, config and agent definitions before dispatching. Run files under `.agents/runs/` are read by absolute path, so they don't need committing.
- If `ios-implementer` isn't available, use `subagent_type: "general-purpose"` and prepend the agent file's body to the prompt.

## Headless processes

For long runs, CI, or when the orchestrating session may restart:

```bash
python3 <skills>/ios-orchestrator/scripts/spawn.py wave <run> 1      # starts up to max_parallel, queues the rest
python3 <skills>/ios-orchestrator/scripts/spawn.py wait <run>        # run in a background shell; exits when all are done
python3 <skills>/ios-orchestrator/scripts/spawn.py status <run>      # pids, result lines, time-guard status
python3 <skills>/ios-orchestrator/scripts/spawn.py stop <run> <stream>
```

Each process runs `claude -p <prompt> --output-format json --permission-mode <config> --allowedTools <config> --settings <run>/hooks.settings.json` in `.claude/worktrees/<run>-<stream>`. The settings file carries the time-guard hooks with absolute paths, so they run in the worktree too. A headless implementer is a top-level session, so it can spawn reviewer subagents and run its own review loop.

Permissions: headless agents can't answer prompts. `orchestrator.headless_allowed_tools` lists what they may run. Keep it to build, test, git and file tools. Never add push, deploy or network tools.

## Monitoring

- `timeguard.py status --all --run <run>`: time used against budget, signals, and `NO ACTIVITY` for agents quiet for more than 10 min.
- `orchestrate.py status <run>`: stream states, dispatches, branches, and the next action.
- A stream that has gone quiet: check its time-guard signals first. Then (headless) read `logs/<stream>.err`. In-session, wait for the notification, or stop it and re-plan.

## Review handoff (in-session implementers)

In-session subagents can't spawn subagents, so their prompt tells them to stop after a green gate and report `Review: pending`. Then:

1. Size the stream's diff: `complexity.py --base <base_sha>`, run inside the stream's worktree (`cd` there in the same command).
2. Initialise the ledger at `<run>/review/<stream>` and spawn `ios-reviewer`s, all in one message, with the worktree path in the prompt.
3. `findings.py ingest`. If blocking findings exist, `SendMessage` the **same implementer** (the agent id from its launch): "Fix the findings in `<run>/review/<stream>/loop-1.md`, resolve each id, run the gate, commit, reply with the resolved ids." Its context is intact, so it doesn't re-read.
4. Repeat until `findings.py next` says stop.

## Merging

```bash
orchestrate.py merge <run> --dry-run
orchestrate.py merge <run>
```

- Merges `done` (and `overrun` with committed work) streams into the current branch in wave order, with `--no-ff`. Already-merged branches are skipped.
- On conflict it stops and lists the files. Resolve by keeping both streams' intent (both registrations, both routes), commit, and run it again.
- After each wave: the gate on the merged branch, then render the next wave's prompts. They take the new HEAD as their base.

## Cleanup

`orchestrate.py cleanup <run> --branches` removes the worktrees of merged or dropped streams and deletes merged `agent/<run>/*` branches. In-session subagent worktrees with no changes are removed by Claude Code automatically. Ones with changes stay until cleaned up here, or until Claude Code's periodic sweep.
