---
name: ios-review-loop
description: Review an iOS/Swift change in loops until it is clean - size the diff, run the formatter, linter, build and tests as a gate, send fresh read-only reviewers (one per area for big changes), track findings across loops, fix and verify. Use after implementing a feature or fix, before a PR, or when asked to review, polish or check whether a change is ready to merge.
argument-hint: "[size | loop | status | summary] [--base <ref>]"
---

# Review loops (Swift 6, iOS 26+)

**Machines check what machines can. Fresh eyes check the rest. Loop until the blockers are gone, then stop.**

One review pass misses what a fix introduces, and endless passes waste the time you saved. This skill sizes the change, then runs a fixed number of loops. Each loop is gate → review → fix → verify. The linter and formatter run first, so reviewers never spend a token on style. Large changes that span several areas get one reviewer per area in parallel, plus one integration pass over the seams.

## Workflow

1. **Size the change:**
   ```bash
   python3 <skills>/ios-review-loop/scripts/complexity.py --base <base-branch>
   ```
   It prints the tier (S/M/L/XL), the number of loops, the areas (with `*` on substantial ones), the risks per area (concurrency, persistence, security, navigation, SwiftUI, public API, config), the skills to focus with, and whether to split. Pass `--json` when you script it.
2. **Open a ledger:** `findings.py init --dir .agents/runs/<run>/review/<scope> --max-loops <loops>`. Use `<scope>` = the workstream name, or `integration`.
3. **Loop N:**
   1. **Gate.** Run `gate.py --fix` (formatter and `swiftlint --fix` on changed files), then `gate.py` (format check, lint, build, test, extra checks). Fix every failure yourself before reviewing. A red gate wastes a reviewer. Check what it will run with `gate.py detect`, and configure missing commands in `.agents/config.json` (`references/tooling.md`).
   2. **Review.** Spawn `ios-reviewer` subagents with the prompt from `templates/reviewer-prompt.md`. Use one reviewer when not split. When split, use one per substantial area, all in **one message** so they run in parallel (`references/parallel-review.md`). Each writes `loop-N.<area>.json`.
   3. **Ingest:** `findings.py ingest --dir <D> --loop N <files…>`. Read `loop-N.md`.
   4. **Fix** every blocker and major, plus minors that take under a minute. Mark each finding: `findings.py resolve --dir <D> <id…> --status fixed`, or `wontfix|invalid --note "<why>"`. Commit: `fix(review): loop N - <summary>`.
   5. **Decide:** `findings.py next --dir <D>` returns one of:
      - `continue`: open blockers or majors remain and loops remain.
      - `stop-clean`: nothing blocking is open.
      - `stop-cap`: the loop cap was reached. One extra loop is allowed only while a **blocker** is open.
      - `stop-diverging`: fixes are creating new blocking issues. Stop and escalate to the user or orchestrator with the ledger.
4. **Split changes** (`split: true`): run steps 3.1–3.5 per area (reviewers in parallel; fixes in this session, or in parallel worktrees through `ios-orchestrator` when areas are large and disjoint). Then run **one integration loop** over the whole diff, focused on the seams: DI wiring, navigation between features, shared models, concurrency across layers.
5. **Finish:** the gate passes, then `findings.py summary --dir <D>` goes into the PR description or workstream report.

## Loops by tier

| Tier | Typical change | Loops | Reviewers | Time per loop |
|---|---|---|---|---|
| S | ≤ 150 LOC, one area, no high risk | 1 (+1 if a blocker was found) | 1 | 5 min |
| M | ≤ 600 LOC, ≤ 2 areas, or S with high risk | 2 | 1 | 8–10 min |
| L | ≤ 1,500 LOC, ≤ 4 areas, or M with 2+ high-risk kinds | 3 | 1, or 1 per area when 3+ areas | 10–15 min |
| XL | Bigger | 3 per area + 1 integration | 1 per area (max 4) + integration | 15 min |

High-risk code (concurrency, persistence/migrations, security) bumps the tier, and reviewers check it first. If tests are missing for > 100 LOC of new logic, expect a `missing tests` major.

With `ios-time-guard`, mark each loop as a phase: `timeguard.py phase review-1 --budget 10m`.

## What reviewers look for

In priority order (`references/checklist.md` has the full list and severity guide):

1. **Correctness:** wrong behaviour, regressions, unhandled states (loading, empty, error, offline, cancelled), edge input.
2. **Concurrency:** data races, wrong isolation, missing cancellation, main-thread blocking, reentrancy (`swift-concurrency-pro`).
3. **Architecture:** layer boundaries, navigation outside coordinators/flows, singletons, cross-feature imports (`ios-architecture`, plus `audit.py` as a gate `extra`).
4. **SwiftUI:** data flow, identity, expensive `body`, deprecated APIs (`swiftui-pro`).
5. **Accessibility and localisation:** labels, Dynamic Type, hard-coded strings (`ios-localization`).
6. **Security and privacy:** secrets, logging personal data, Keychain use.
7. **Tests:** new logic covered at behaviour level, determinism (`swift-testing-pro`; behaviour journeys too, if the project already has a headless core).

Severities: **blocker** (crash, data loss, security hole, broken main path, data race) · **major** (wrong edge-path behaviour, missing state, boundary violation, missing tests for new logic, inaccessible control) · **minor** (maintainability) · **nit** (taste). Nits never block.

## Rules

1. **Gate before review, every loop.** *Why:* a reviewer reading code that doesn't build, or that the linter would flag, produces noise and costs a loop.
2. **Reviewers are fresh and read-only.** The implementer never reviews its own diff in the same context, and reviewers never edit. *Why:* an author's context hides its own assumptions. A reviewer that also fixes stops reviewing.
3. **Every finding has a failure scenario.** "When X happens, Y goes wrong," with file:line and a fix. *Why:* findings without a scenario are opinions, and agents waste loops arguing with them.
4. **Fix the cause, not the comment.** If a finding reveals a pattern, fix every instance in the diff. *Why:* fixing one instance invites the same finding next loop.
5. **Verify fixes in the next loop.** Reviewers get the list of ids marked fixed and confirm each one. *Why:* "fixed" claims are often partial, and a rejected fix reopens the finding automatically.
6. **Respect the stop rule.** Don't add loops beyond the cap except for an open blocker, and stop on divergence. *Why:* after the cap, extra loops find taste, not bugs, and the time is better spent on the next task.
7. **`wontfix` needs a reason.** The ledger refuses it without `--note`. *Why:* the PR reviewer and the next agent need to know it was a decision, not an oversight.
8. **Lint only what changed** (the default). *Why:* pre-existing violations elsewhere are a separate clean-up. Mixing them in hides the change's own issues and bloats the diff.

## Output

Report: tier and loops run; the decision (`stop-clean` / `stop-cap` / `stop-diverging`); `findings.py summary` (loops table, open minors accepted for follow-up, waived findings with reasons); the gate result; the commits made per loop.

## Files

| Need | Read |
|---|---|
| Loop mechanics, stop rules, divergence, commits, time per loop | `references/loops.md` |
| Review checklist by category with severity guide | `references/checklist.md` |
| Splitting by area, parallel reviewers and fixers, integration loop | `references/parallel-review.md` |
| Formatter/linter/build/test detection, `.agents/config.json` commands | `references/tooling.md` |
| Reviewer subagent definition (copy to `.claude/agents/`) | `templates/agents/ios-reviewer.md` |
| Prompt for each reviewer | `templates/reviewer-prompt.md` |
| Sizing, gate, ledger | `scripts/complexity.py`, `scripts/gate.py`, `scripts/findings.py` |
