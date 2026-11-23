---
name: ios-time-guard
description: Time-box an agent's task with Claude Code hooks - flag re-reads, repeated build or test errors, slow builds and long stretches without edits, nudge with a concrete fix, pause work after the budget and grace, and collect a reason-coded overrun report for better prompts. Use for timed or delegated tasks, or when an agent seems stuck, slow or keeps re-reading files.
argument-hint: "[setup | start <budget> | status | report | digest]"
---

# Time guard (Claude Code hooks)

**Every task has a clock, every stall gets a nudge with a fix, and every overrun leaves a reason the next prompt can use.**

The goal is speed, not saving tokens. An agent that re-reads the same three files, retries the same build error, or waits on a 4-minute simulator build is wasting the team's wall-clock time. This skill makes those patterns visible while they happen, through `PostToolUse` hook messages the agent sees right after the offending call. It caps the damage with a budget, and turns each overrun into a reason code and a concrete prompt fix for the orchestrator (`ios-orchestrator`).

## Workflow

1. **Set up once per project** (the orchestrator does this in its setup):
   ```bash
   python3 <skills>/ios-time-guard/scripts/timeguard.py install-hooks          # personal: .claude/settings.local.json
   python3 <skills>/ios-time-guard/scripts/timeguard.py install-hooks --shared # team: .claude/settings.json + commit .agents/bin/
   python3 <skills>/ios-time-guard/scripts/timeguard.py selftest              # 14 checks, ~2 s
   ```
   Hooks cost about 5 ms per tool call when nothing is timed, and about 55 ms while a timer runs. Restart open sessions after installing so they load the hooks.
2. **Start the clock** as the agent's first command (the orchestrator puts this in every prompt, see `templates/prompt-snippet.md`):
   ```bash
   python3 .agents/bin/timeguard.py start --agent <workstream> --task "<one line>" --budget 45m --run <run-id> \
     --phase recon --phase-budget 5m
   ```
   The hook binds the timer to the calling agent (subagent `agent_id`, or the session) on this call.
3. **Mark phases** as the work moves on: `timeguard.py phase implement --budget 25m`, then `phase verify --budget 10m`, then `phase review --budget 10m`. Recon, plan and review phases don't count toward the no-progress signal.
4. **Save facts, don't re-read.** `timeguard.py note "ItemRepository.items() is async throws, sorted by date"`. After a compaction, run `timeguard.py notes` before opening any file again.
5. **React to nudges.** Each `Time guard:` message names the pattern and the fix (`references/signals.md`). Follow it on the next call. Don't argue with it, and don't retry the same thing.
6. **Finish:** `timeguard.py finish`. If over budget or stuck, `timeguard.py report` writes a draft with the facts filled in. Add the reason codes, what would have made it fast, and the state of the work. Then `finish --status overrun|blocked` and return the report path in the final message.
7. **Orchestrator:** `timeguard.py status --all --run <run>` while agents work (it shows the stalled ones). When they're done, run `timeguard.py digest --run <run> --write` and apply the fixes before re-dispatching (`references/reports-and-learning.md`).

## What it watches

| Signal | Default trigger | The agent is told to |
|---|---|---|
| Re-reading | Same file (and offset) read 3× with no edit to it | Note the facts, Grep or read only the lines needed |
| Repeated search | Same Grep/Glob 3× | Note the result, move on |
| Same error | Same build/test error signature 2× in a row | Stop retrying: one hypothesis, one change; on the next repeat, report and return |
| Slow build | > 150 s (`xcodebuild`, `swift build`, `build_sim`, `scripts/build.sh`) | Build less (one package/scheme, no clean), and use the project's headless tests if it already has a headless core |
| Slow tests | > 240 s | Run only the touched suite (`-only-testing`, `--filter`), and existing headless tests first |
| No progress | No edits for 12 min (≥ 8 calls) or for 30 calls, outside recon/plan/review phases | Write the plan as a note and start editing, or report the blocker |
| Phase over | A phase past its own budget | Wrap the phase up or cut scope |
| Budget | 50 %, 75 %, 90 % warnings; 100 % = overrun | Prioritise must-haves; at 100 %, commit, report and return |
| Stuck | 3 escalated signals (a repeated re-read, repeated error, repeated no-progress) | Stop now, report and return |

Thresholds live in `.agents/config.json` under `"time_guard"` (`references/signals.md`).

## Modes

- **enforce** (default, used for orchestrated agents): once the budget plus 15 % grace is spent, or once the agent is judged stuck, `PreToolUse` denies work tools. Only `git add/commit/status/diff/log/stash`, `timeguard.py` and edits to the report and notes stay allowed. The agent can still save its work and explain, but can't keep spinning.
- **coach** (`--mode coach`, for interactive sessions and read-only reviewers): the same nudges, with nothing denied.

Only the orchestrator or the user extends a budget: `timeguard.py extend --by 15m --reason "API spec changed"`. An agent never extends its own.

## Budgets

Size them from the plan, not from a feeling (`references/budgets.md`):

| Workstream | Budget | Phases (recon / implement / verify / review) |
|---|---|---|
| S: one file or screen tweak | 20–30 min | 3 / 12 / 5 / 5 |
| M: one screen or one layer slice | 45–60 min | 5 / 30 / 10 / 10 |
| L: a feature slice across layers | 75–90 min | 8 / 45 / 15 / 15 |
| Bigger | Split it. No single agent gets more than 90 min. | |

Add 5–10 min to the first build in a fresh worktree (a cold DerivedData). If the project already has a headless core, verify logic with its `swift test` and save the simulator for one visual check.

## Rules

1. **Start the timer before the first real step.** *Why:* the first 10 minutes of recon are where most re-reading starts, and an unbound agent is invisible to the orchestrator.
2. **A nudge changes the next action.** Never answer a repeated-error nudge with the same command. *Why:* each retry of a 3-minute build costs 3 minutes. The nudge exists to break the loop.
3. **Notes beat re-reading.** Write down any fact you looked up twice. *Why:* compaction and long contexts lose details, and reading a file again costs more than reading your one-line note.
4. **Over budget means stop and explain, not push through.** *Why:* the orchestrator can re-plan, split the work or fix the prompt only if it hears about the problem. An agent quietly going 2× over blocks every wave after it.
5. **Reports are evidence, not apologies.** Give one reason code per real cause with one line of proof, and say what the prompt should have contained. *Why:* the digest turns those lines into prompt fixes. Vague reports teach nothing.
6. **Hooks must never break a session.** The hook swallows its own errors (into `.agents/time/hook-errors.log`) and does nothing for agents without a timer. *Why:* a time tool that blocks work because of a bug is worse than none.

## Output

When you finish a timed task, end your final message with:
- `Time: <used>/<budget> (<status>)`, plus the report path if one was written.
- The top two reason codes, if over budget.

When reporting for the orchestrator, include the digest's "Prompt and plan fixes" section.

## Files

| Need | Read |
|---|---|
| Every signal, its config key, how detection works, tuning | `references/signals.md` |
| Report format, reason codes, digest, curating `learnings.md` | `references/reports-and-learning.md` |
| Sizing budgets and phases; iOS build-time realities | `references/budgets.md` |
| The block to paste into a sub-agent prompt | `templates/prompt-snippet.md` |
| CLI, hooks, install, selftest | `scripts/timeguard.py` |
