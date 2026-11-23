# Deadline mode: a whole run against the clock

Use it for hackathons, demos, prototypes, spikes, release cut-offs, or any timed assignment. Per-agent budgets (`ios-time-guard`) keep each stream honest. Deadline mode keeps the **whole run** honest: it fixes a time box, freezes features at 75 % of it, and tells you what to cut when the plan no longer fits.

## Turning it on

```bash
orchestrate.py deadline <run> --in 4h            # time box from now
orchestrate.py deadline <run> --at 18:00         # or a clock time (tomorrow if already past)
orchestrate.py deadline <run> --in 6h --freeze 0.8
orchestrate.py deadline <run> --clear
```

Give every stream a `priority` in `plan.json`: `must` (the default), `should` or `nice`. Map them from the acceptance criteria: requirements the brief states explicitly are `must`, and polish and extras are `nice`.

## What changes

- `orchestrate.py status` (and `size`) starts with the deadline line, then one of these verdicts:
  - **On track:** the remaining critical path, plus merge and review per wave and the wrap-up, fits before the freeze.
  - **BEHIND:** cut `nice` streams first, then `should` (latest waves first). If the must-haves still don't fit, tell the user now and agree what to drop or stub.
  - **FEATURE FREEZE** (past `freeze_at`): don't dispatch new feature streams. Only fixes, tests and wrap-up.
  - **PAST DEADLINE:** stop feature work and wrap up what is merged.
- Every rendered prompt gets the deadline, the freeze time and the stream's priority, plus the instruction to stop at a working, committed state at the freeze.
- `report` says how early or late the run finished.

## Default time box (4 h; scale proportionally)

| Slot | Share | Minutes (4 h) | Output |
|---|---|---|---|
| Setup and intake | 6 % | 0–15 | Project ready (`ios-project-setup`), `feature.md`, design snapshot |
| Context pack, plan, foundation | 13 % | 15–45 | `context.md`, `plan.json`, wave 0 merged (models, protocols, mocks, design system, navigation shell, DebugLaunch) |
| Feature waves | 50 % | 45–165 | Streams screen by screen: build → verify (`ios-sim-verify`) → commit |
| Data and edge cases | 12 % | 165–195 | Live service, loading/empty/error, input validation |
| **Feature freeze** | **75 %** | **180** | Nothing new after this |
| Polish | 10 % | 195–220 | Small/large iPhone checks, the `l10n_matrix.sh` pass, accessibility, 1–2 meaningful animations |
| Wrap-up | 8 % | 220–240 | `references/wrapup.md` |

Tests run in parallel from the first feature wave (the `test-writer` agent, or journeys in each stream). They are not a slot at the end.

## Rules under a deadline

1. **Working beats complete.** A smaller app that runs flawlessly beats a bigger one that crashes. Main is never broken at a wave boundary.
2. **Requirements are a checklist.** Re-read `feature.md` at the waves → data transition and again at wrap-up. A missed explicit requirement costs more than any polish gains.
3. **Decide, don't ask.** Pick sensible defaults and record them under "Assumptions". Ask the user at most 3 questions, only when the answer changes architecture.
4. **Stub what's blocked for more than 15 minutes.** Stub it behind a clear TODO with the AC id, list it under known limitations, and move on.
5. **Commit after every green step.** A working commit is a free rollback.
6. **Two polish rounds per screen at most.** Spend leftover time on states and tests.
7. **No surprise dependencies.** Standard library and Apple frameworks, unless the brief asks for something else.
8. **Context hygiene.** `/compact` after each wave with a focus line ("keep plan status and open issues"). Big logs stay in files.

## Status cadence

Run `status` at every wave boundary and whenever a stream returns. When it says BEHIND, act on it then and there: drop or shrink the cheapest `nice` stream before the next dispatch. Cutting late costs a half-finished stream on top of the time.
