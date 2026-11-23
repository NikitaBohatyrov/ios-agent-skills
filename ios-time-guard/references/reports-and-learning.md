# Reports, reason codes and the learning loop

## The report

`timeguard.py report` writes `.agents/runs/<run>/reports/<agent>.time.md` (or `.agents/time/reports/` without a run). The script fills in:

- Status, budget, used, branch and worktree.
- A timeline of phases (budget vs used).
- Every signal with a timestamp, the most re-read files, slow commands with durations, tool calls and edits.

The agent fills in three sections. Each line has to be checkable by someone else:

```markdown
## Why it took longer
- missing-context: searched for where AppContainer registers repositories 4 times (Grep x4)
- slow-build: 3 full app builds at ~4 min each to check view model logic

## What would have made it fast
- The prompt should have said: repositories are registered in App/AppContainer.swift live()/mock()
- The context pack should have included: the OrdersRepository protocol signature
- Tooling or commands: run `headless.py test Packages/AppCore --filter Orders` instead of the app build

## State of the work
- Done and committed: OrdersListViewModel + 4 journeys (abc123)
- Not done: pagination
- Next step to finish: add `.loadMore` action; fixture `ordersPage2`
```

## Reason codes

| Code | Means | Typical fix the digest proposes |
|---|---|---|
| `unclear-requirements` | Acceptance criteria were ambiguous or missing | Testable criteria in `feature.md`; ask the user before dispatch |
| `missing-context` | Had to rediscover paths, conventions or facts | Add them to `context.md` and the prompt's context pack |
| `re-reading` | Re-read files to recover facts | Key facts in `context.md`; `note`/`notes` discipline |
| `wrong-plan` | The given approach was wrong | Spike first, or name the reference implementation |
| `task-too-big` | Workstream bigger than its budget | Split by screen or layer; ≤ 90 min per stream |
| `approach-churn` | Tried several approaches | Name the approach and a file to mirror |
| `slow-build` | Builds dominated the time | One scheme, no clean, warm worktrees; existing headless tests where the project has them |
| `slow-tests` | Test runs dominated | Touched suites only; headless first |
| `flaky-test` | Reruns of non-deterministic tests | Inject clocks and fixtures; quarantine |
| `tooling-failure` | Simulator, Xcode, MCP or scripts broke | Known fix into learnings; preflight in setup |
| `environment` | Signing, permissions, network, missing tools | Preflight in orchestrator setup |
| `dependency-blocked` | Waited on another stream | Contract-first wave 0 |
| `merge-conflict` | Touched another stream's files | Disjoint owned paths; shared files to one owner |
| `scope-creep` | Did unrequested work | Explicit out-of-scope list |
| `external-blocker` | Needed a human decision or access | Resolve in intake |

## Digest

```bash
python3 .agents/bin/timeguard.py digest --run <run>            # print
python3 .agents/bin/timeguard.py digest --run <run> --write    # also append candidates to .agents/learnings.md
```

The digest ranks reasons by what agents reported (weighted ×2) plus what the signals imply: `reread` → re-reading, `slow-build`/`slow-test` → slow builds/tests, `same-error`/`no-progress` → approach churn, `search-repeat` → missing context. So it stays useful when an agent writes a thin report. It ends with **Prompt and plan fixes to apply before re-dispatching**.

## How the orchestrator uses it

1. **During the run:** `timeguard.py status --all --run <run>` shows each agent's use against budget, its signals, and `NO ACTIVITY Nm` for agents that have gone quiet. A stalled background agent is visible before it returns.
2. **When an agent returns over budget or blocked:** read its report and run the digest for the run. Then rewrite that workstream's prompt using the fixes: add the missing paths and facts to the context pack, split the remaining work, name the approach, and set the commands. Re-dispatch the remainder from the agent's committed branch. Never resend the same prompt unchanged.
3. **After the run:** `digest --write`, then curate `.agents/learnings.md` (next section).

## Curating `.agents/learnings.md`

`learnings.md` is committed and read by the orchestrator before it writes any prompt. The digest only appends *candidates*. A human or the orchestrator turns them into project facts:

```markdown
## Project facts for prompts
- Repositories are registered in App/AppContainer.swift (live() and mock()); new ones go in both.
- Full app build is ~4 min cold, ~40 s incremental; verify logic with `swift test --package-path Packages/AppCore`.
- Snapshot tests need the iPhone 16 simulator; others fail on pixel diffs.

## Prompt rules that paid off
- Name a file to mirror for every new screen ("like Features/Orders/List").
- Wave 0 lands protocols + fixtures before parallel UI work.
```

Delete candidates that are generic or wrong. Keep the file short: it is pasted into prompts, and a long file is itself a cause of re-reading.
