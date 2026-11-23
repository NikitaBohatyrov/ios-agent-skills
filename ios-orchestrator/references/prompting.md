# Prompting sub-agents

## Anatomy of a good implementer prompt

`templates/implementer-prompt.md` has every section. What makes each one work:

| Section | Make it | Avoid |
|---|---|---|
| Goal | One outcome in user terms | A list of files to change |
| Branch and base | Exact SHA and branch | "Work on the feature branch" (a worktree may start elsewhere) |
| Scope | Owned globs, read globs, the explicit out-of-scope list | "Be careful with other files" |
| Context pack | The path to `context.md` plus the 3–6 files that matter, each with its purpose | "Explore the codebase" |
| Approach + mirror | "Like `Features/Cart/List`: VM with `State`/`Action`, journeys in `BehaviorTests`" | No reference (the agent invents a style) |
| Acceptance criteria | AC ids with exact behaviour, each needing evidence | "Make it work well" |
| Commands | Exact build/test/gate commands, fastest first | "Run the tests" |
| Time budget | Budget, phases, the time-guard commands | Open-ended time |
| Review | What to do with and without the Agent tool | Silence (the agent skips review or improvises) |
| Definition of done | Checkable list | "When finished" |
| Report | The exact format | Free text you then have to parse |

Keep a prompt under ~20k characters. Long background belongs in `context.md`, which all streams share.

## Improving a rendered prompt before dispatch

Read each prompt as if you were the agent, with no other context:

1. Could I start editing within 5 minutes, using only what's named here? If not, add the missing paths or facts to `context.md` (for everyone) or to `notes` (for this stream).
2. Is there a file to mirror for every new type I'd create?
3. Do I know how to prove each criterion, with a command or test name?
4. Do I know which files I must not touch, and what to do instead (e.g. "list the registration in your report")?
5. Are the gotchas from `learnings.md` relevant here stated in this stream's notes?

Then re-render (`orchestrate.py prompts`) and lint (`lint-prompts`).

## Re-prompting after an overrun or block

The time report and the digest give reasons. Apply the matching fix to the stream's plan entry, then re-render. Rendering writes `<stream>.v2.md`, because dispatch counts are tracked in `state.json`.

| Reason in report | Change in the prompt or plan |
|---|---|
| `missing-context` | Add the missing paths, signatures and facts to `context.md`. Quote the key signatures in `notes`. |
| `re-reading` | Put the re-read file's key facts in `context.md`. Narrow `reads`. Remind the agent about `timeguard.py notes`. |
| `unclear-requirements` | Rewrite the affected ACs as Given/When/Then, or ask the user, then update `feature.md`. |
| `wrong-plan` / `approach-churn` | Write `approach` explicitly and point `mirror` at a concrete file. Consider a 10-min spike by the orchestrator first. |
| `task-too-big` | Split the remainder into two streams, or move part to the next wave. |
| `slow-build` / `slow-tests` | Put headless commands in `verify`, use `-only-testing`, build one package, and add a "never clean" note. If the project already has a headless core, put its tests in `verify`. Don't introduce one unless the user asks (`ios-headless-cli` is manual-only). |
| `dependency-blocked` | Merge the dependency first, or move the shared piece to wave 0. |
| `merge-conflict` | Fix ownership: move the shared file to integration, add it to `out_of_scope`. |
| `tooling-failure` / `environment` | Fix the environment in the orchestrator session, add the fix to `learnings.md`, then re-dispatch. |

Fill `continuation` in the stream's plan entry with what's done (commits from the report), what's left (the report's next step), and what changed in the prompt and why. The rendered prompt then includes a **Continuation** section, and the agent resumes from its branch instead of starting over.

Two re-dispatches at most. A third overrun means the plan is wrong. Stop and show the user the reports and the digest.

## Prompts for reviewers

Use `ios-review-loop/templates/reviewer-prompt.md`. When an in-session implementer reports `Review: pending`, give the reviewer the stream's worktree path, so it can run `git -C <worktree> diff <base> -- <files>` without touching the main checkout.

## Prompts for the integration stream

The integration stream gets every stream's report (paths only), the list of registrations each stream asked for, and the end-to-end criteria. Its `owns` covers the hot files. Its `verify` runs a cross-feature journey and one simulator smoke check.
