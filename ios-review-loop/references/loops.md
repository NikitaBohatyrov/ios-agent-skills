# Loop mechanics

## One loop

```
gate --fix → gate → [reviewers in parallel] → ingest → fix + resolve → commit → next
```

| Step | Command | Who |
|---|---|---|
| Auto-fix style | `gate.py --fix` | implementer |
| Gate | `gate.py` (until green) | implementer |
| Review | `ios-reviewer` subagent(s), `templates/reviewer-prompt.md` | fresh subagents |
| Ingest | `findings.py ingest --dir D --loop N loop-N.*.json` | implementer |
| Fix | edit, `findings.py resolve …` | implementer |
| Commit | `git commit -m "fix(review): loop N - …"` | implementer |
| Decide | `findings.py next --dir D` | implementer |

The implementer is the agent that wrote the code: the workstream agent, or the main session. Reviewers never fix.

## Stop rules

`findings.py next` applies them in order:

1. **stop-clean:** no open blocker or major. Open minors and nits are listed in the summary as accepted follow-ups.
2. **stop-diverging:** from loop 2 on, if this loop reported at least as many blocking findings as the last and some of them are new or reopened. Fixes are breaking things faster than they fix them. Stop, write up the ledger, and escalate: the plan or approach needs a human or the orchestrator, not another loop.
3. **continue:** loops done < cap, or loops done = cap with an open **blocker** (one extra loop at most).
4. **stop-cap:** otherwise. The remaining majors go into the report or PR as known issues, each with a line on the risk.

## What counts as fixed

- The code changed so that the failure scenario can no longer happen, and the gate passes.
- Where practical, a test pins it: a Swift Testing case, or a headless journey if the project already has a headless core.
- The next loop's reviewer confirms it (`verified`). A `still-open` verdict reopens it.

`wontfix` (a deliberate decision, e.g. out of scope or accepted risk) and `invalid` (the reviewer was wrong, with the reason) need `--note`.

## Commits

One commit per loop keeps the history reviewable and makes each loop revertable:

```
fix(review): loop 1 - cancel stale fetches, show empty state, label favourite button
fix(review): loop 2 - test empty state; rename pagination cursor
```

Don't squash loops before the PR is reviewed. Squash on merge if the team prefers.

## Time per loop

| Tier | Gate | Review (parallel) | Fix | Total |
|---|---|---|---|---|
| S | 1–2 min | 2–3 min | 2–5 min | ~10 min |
| M | 2–4 min | 3–5 min | 5–10 min | ~15 min |
| L | 3–6 min | 4–8 min | 10–15 min | ~25 min |

The gate dominates when it builds the whole app. If the project already has a headless core, its test step takes seconds. Configure `commands.test` to run the headless suite plus only the touched simulator suite.

## When the loop finds a design problem

A finding such as "this view model mixes two screens' state", or "the repository should own caching", is not a loop-sized fix. Mark it `wontfix --note "design: needs follow-up <ticket>"` if the change is otherwise safe. If the change is unsafe as is, stop and escalate.
