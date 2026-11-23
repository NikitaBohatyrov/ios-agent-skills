# Sizing budgets and phases

## Start from the work, not the clock

Estimate each workstream from what it touches, then pick the budget from the table. If the estimate lands above 90 minutes, split the workstream instead of granting more time.

| Signal in the plan | Adds |
|---|---|
| New screen with 3–4 states (loading/empty/error/loaded) | 25–35 min |
| New view model + journeys on a headless core | 15–25 min |
| New repository + DTO mapping + fixtures | 15–20 min |
| Navigation or deep-link change | 10–15 min |
| Persistence model change (SwiftData/Core Data) | 20–30 min, plus migration risk |
| Concurrency-heavy code (actors, streams, cancellation) | +30 % |
| Unfamiliar area with no file to mirror | +20 %, or a 10-min spike first |
| First build in a fresh worktree | +5–10 min (cold DerivedData) |

## Phase split

| Phase | Share | Notes |
|---|---|---|
| `recon` | 10 % | Read the context pack and only the files it names. No exploring beyond them unless something is missing; then note what was missing. |
| `implement` | 50–55 % | Edit in batches; build or test after each logical chunk, not after each line. |
| `verify` | 15–20 % | Existing headless tests first (if the project has a headless core), one simulator look if UI changed (`ios-sim-verify`). |
| `review` | 15–20 % | `ios-review-loop` iterations for this workstream. |

## iOS build-time realities

- **Each worktree has its own DerivedData.** The first `xcodebuild` in a new worktree is a cold build, often 2–10 min on a large app. Budget for it once, and don't run `clean`.
- **Parallel xcodebuilds compete for CPU.** More than 2–3 simultaneous app builds on one Mac slow all of them down. The orchestrator caps concurrency (`ios-orchestrator`).
- **Headless beats simulator for logic.** `swift test` on a core package typically finishes in seconds. A simulator test run means build + boot + install + run. If the project already has a headless core and the time guard flags `slow-test` repeatedly, move the check to that suite. Setting one up is a separate, opt-in decision (`/ios-headless-cli`).
- **One scheme, one destination.** Build the scheme you changed for one simulator. Build all schemes and destinations once, at integration.
- **Batch verification.** Three edits then one build beats three edit-build cycles.

## Extending

An extension is a decision, not a reflex. Extend (`timeguard.py extend --by 15m --reason "..."`) only when:

- the remaining work is known and small (the report's "Next step to finish" is one item), and
- splitting or re-prompting would cost more than the extension.

Otherwise, take the report, fix the prompt, and re-dispatch the remainder.
