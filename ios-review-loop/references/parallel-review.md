# Parallel review for changes that span the app

`complexity.py` sets `split: true` when the change has 3+ substantial areas (≥ 80 weighted LOC each) or is XL. Then one reviewer per area is faster and finds more, because each reviewer reads a smaller, coherent diff with the right focus.

## Reviewers: always parallel, same checkout

Reviewers are read-only, so they share the current checkout. There's no worktree and no build. Spawn them all in **one message** so they run concurrently:

```
Agent(subagent_type: "ios-reviewer", description: "Review Features/Orders loop 1", prompt: <reviewer-prompt for Orders>)
Agent(subagent_type: "ios-reviewer", description: "Review Features/Cart loop 1",   prompt: <reviewer-prompt for Cart>)
Agent(subagent_type: "ios-reviewer", description: "Review Data loop 1",            prompt: <reviewer-prompt for Data>)
```

Each prompt names only its area's files (from `complexity.py --json` → `areas[name].files`), its focus list, and its output file `loop-N.<area-slug>.json`. Cap at 4 reviewers. Merge small areas into the nearest substantial one.

If the `ios-reviewer` agent isn't installed, use `subagent_type: "general-purpose"` and paste the agent file's body at the top of the prompt.

## Fixers: parallel only when it pays

Fixing needs builds, and builds are where parallel iOS work gets expensive (each worktree builds cold, and parallel `xcodebuild`s fight for the CPU). Pick by the number of blocking findings and how the areas are laid out:

| Situation | Fix how |
|---|---|
| ≤ 8 blocking findings in total | Sequentially in the current session: one warm build, one commit per loop |
| Many findings, areas disjoint (no shared files), each area ≥ 15 min of fixing | One fixer per area in parallel worktrees, dispatched by `ios-orchestrator` with that area's `loop-N.md` section and a time budget |
| Findings in shared files (DI container, routes, shared models) | The integrator fixes them after the area fixers merge |

When fixers run in worktrees, each one commits on its branch and reports back. The orchestrator merges them, re-runs the gate, and the next loop reviews the merged result.

## Integration loop

After the per-area loops stop, run one more loop over the whole diff with a single reviewer focused on the seams:

- DI wiring: is every new dependency registered (live and mock), and passed the right way?
- Navigation between features: routes, outputs and deep links still connect.
- Shared models and protocols: do all conformers and callers agree?
- Concurrency across layers: isolation of values crossing from Data to Features.
- End-to-end behaviour: the acceptance criteria hold when the pieces run together (a headless journey across features if available).

The integration loop has its own ledger (`review/integration`) and normally a cap of 1, or 2 if a blocker is found.

## Workstreams from the orchestrator

When `ios-orchestrator` runs parallel workstreams, each workstream runs its own review loop (sized on its own diff) in its worktree before it reports done. The orchestrator then runs the integration loop on the merged feature branch. That's the "multiple sessions for different parts" mode: each part is reviewed and fixed in parallel, and only the seams are reviewed at the end.
