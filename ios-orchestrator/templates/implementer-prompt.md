# Workstream `{{STREAM}}` - {{FEATURE}} (run {{RUN}}, dispatch {{DISPATCH}})

## Goal
{{GOAL}}

## Continuation
{{CONTINUATION}}

## Branch and base
You work in your own git worktree. Run these first, before anything else:
1. `git status --short && git log -1 --format='%h %s'`
2. If the worktree is clean and HEAD is not `{{BASE_SHA}}`: `git checkout -B {{BRANCH}} {{BASE_SHA}}`. This pins you to the orchestrator's base, because a fresh worktree may start from the default branch.
3. Commit only to `{{BRANCH}}`. Never push, merge, rebase or touch other branches.

## Scope
### You own (create and edit freely)
{{OWNS}}

### Read as needed
{{READS}}

### Out of scope (other streams own these, so don't edit them)
{{OUT_OF_SCOPE}}
{{EXTRA_OUT_OF_SCOPE}}

If you truly must change a file you don't own (a one-line registration in a DI container, say), keep it minimal and list it under "Touched outside scope" in your report.

## Context pack
Read these first, and only these, until you have a concrete reason to look elsewhere:
1. `{{CONTEXT_PATH}}`: repo map, conventions, key types, commands (shared by every stream)
2. `{{FEATURE_PATH}}`: the feature brief
3. The file to mirror: {{MIRROR}}

Approach: {{APPROACH}}

Notes for this stream: {{NOTES}}

Project facts and lessons from earlier runs:
{{LEARNINGS}}

If you look up a fact you'll need again, save it with `timeguard.py note`. If something essential was missing from the context pack, say so in your report (reason `missing-context`), so the next prompt includes it.

## Acceptance criteria
Deliver these, each with evidence (a test name, a scenario, or a command and its output):
{{CRITERIA}}

## Commands
{{COMMANDS}}

Prefer the fastest proof: the project's headless tests (if it already has a headless core) before simulator builds, and the touched suite before the full suite. Never `clean`. Batch several edits per build.

## Time budget
{{TIME_SNIPPET}}

## Review
1. Get the gate green (format, lint, build, tests) and commit.
2. **If you have the Agent tool** (a top-level or headless session): run the `ios-review-loop` skill on your diff against `{{BASE_SHA}}` with at most {{REVIEW_LOOPS}} loop(s), using reviewer subagents. Ledger: `python3 {{REVIEW_SCRIPTS}}/findings.py init --dir {{REVIEW_DIR}} --max-loops {{REVIEW_LOOPS}}`.
3. **If you don't** (you are a subagent): stop after step 1 and report `Review: pending`. The orchestrator will run the reviewers and message you with a `loop-N.md` to fix. Keep your context: fix the findings, mark them with `findings.py resolve`, re-run the gate, commit, and reply with the ids you resolved.

## Definition of done
- Every criterion above is met, with evidence.
- The gate is green on your branch, and new logic has tests (behaviour journeys when there is a headless core).
- No edits outside the owned paths, except those listed in the report.
- Everything is committed on `{{BRANCH}}` (small conventional commits: `feat:`, `test:`, `fix:`).
- The report is written.

## Report
Write `{{REPORT_PATH}}` and end your final message with the same content:

```
Status: done | overrun | blocked
Branch: {{BRANCH}} @ <short sha> · Worktree: <git rev-parse --show-toplevel>
Criteria: <id> ✅/❌ <evidence>, one line each
Changes: <file or area> - <what>, one line each
Tests: <what ran> - <result>
Review: pending | <loops run, decision, open findings>
Touched outside scope: <files or none>
Time: <used>/<budget> (<status>) <time report path if any>
Missing from the prompt or context pack: <facts you had to discover, or none>
Open issues / next step: <or none>
```
