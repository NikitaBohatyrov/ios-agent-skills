# Planning: streams, waves, ownership, agents and worktrees

## Streams

A stream is one agent's unit of work. A good stream:

- takes **20–90 minutes**. Below 20, a worktree's cold build eats the gain. Above 90, split it.
- **owns** a set of paths nobody else in its wave touches.
- can **prove itself alone**: its own tests or scenarios, run against the contract.
- maps to **acceptance criteria** (every criterion is covered by some stream).
- names a **mirror**: an existing file or folder whose structure it copies.

Typical splits for an iOS feature:

| Split by | Streams | When |
|---|---|---|
| Layer | contract (Domain models, protocols, fixtures) → data (repository, DTOs, mapping) + screens | New API-backed feature |
| Screen | one stream per screen (view model + view + journeys) | Several screens on an existing contract |
| Flow | one stream per independent flow | Features with separate entry points |
| Integration | wiring: DI container, routes, deep links, tab entry, analytics | Always last, or owned by the orchestrator |

## Waves

- **Wave 0, the contract:** models, protocols, fixtures/mocks and empty view-model shells if that helps. Small, fast, merged before anything else. Parallel streams then compile against a fixed interface.
- **Wave 1..n, parallel work:** streams with disjoint ownership. A stream may depend only on streams in earlier waves.
- **Last wave, integration:** shared wiring files, navigation between the new screens, deep links, feature-flag gating. Often small enough for the orchestrator to do itself.

## Ownership

`owns` takes glob patterns relative to the repo root. `check` rejects overlaps within a wave: a file matching both patterns, or one pattern's fixed prefix containing the other's. Common traps:

- **Hot files:** `AppContainer.swift`, routers and route enums, `AppRoot`, `Package.swift`, `project.pbxproj`, `Localizable.xcstrings`, `Info.plist`. Give each to one stream (usually integration), and list it as out of scope for the others with a note ("register your repository in the report; the integration stream adds it").
- **String catalogs:** parallel edits to one `.xcstrings` conflict. Let streams use `L10n` keys with default values, and let integration add catalog entries, or give each feature its own table.
- **Tests:** a stream owns the tests that mirror its sources.

## Agents and worktrees

`orchestrate.py size` prints the recommendation. The reasoning behind it:

| Question | If yes |
|---|---|
| Total work ≤ 60 min, or only one stream? | No fan-out. Do it in this session, then review. |
| Does a parallel stream take < 20 min? | Merge it into a neighbour, or run it in the main checkout between waves. |
| More streams in a wave than `max_parallel` (default 3)? | They queue. Raise the limit only on a strong machine, or when streams are headless-only (`swift test`). |
| Do streams need simulator builds? | Keep parallel app builds ≤ 2–3. Each worktree has its own DerivedData, so its first build is cold. Budget +5–10 min for it. |
| Does the project already have a headless core that the stream can verify in? (Never add one unless the user asks: `ios-headless-cli` is manual-only.) | Parallelise freely: `swift build`/`swift test` on a package are cheap. |

**Worktrees:** one per parallel stream. In-session subagents with `isolation: "worktree"` get one automatically, and the agent pins the base commit from its prompt. Headless runs use `.claude/worktrees/<run>-<stream>` on branch `agent/<run>/<stream>`. A continuation (re-dispatch) reuses the stream's branch.

**Models:** implementers default to the session's model (`inherit`). Cheaper models suit mechanical streams (fixtures, string tables, wiring). Keep the strongest model for the orchestrator, the contract stream and reviewers of high-risk code. Set `orchestrator.implementer_model` in config, or pass `model` per Agent call.

## Budgets

Sum the stream estimates from `ios-time-guard` (`references/budgets.md`). Each stream's prompt splits its budget into recon 10 %, implement 55 %, verify 15 % and review 20 %. The wall clock is about the sum over waves of each wave's longest stream, plus merge and integration time (10–20 min per wave). If that's not faster than one agent doing it serially, don't fan out.

## plan.json fields

| Field | Meaning |
|---|---|
| `id` | Short slug; also the time-guard agent name and the branch suffix |
| `wave` | 0-based; a stream depends only on earlier waves |
| `size` | S / M / L (S → 1 review loop, else 2, unless `review_loops` is set) |
| `budget_minutes` | 20–90 |
| `goal` | One or two sentences |
| `owns` / `reads` | Globs: write set / suggested read set |
| `depends_on` | Stream ids in earlier waves |
| `criteria` | AC ids from `criteria` |
| `mirror` | An existing file or folder to copy the approach from |
| `approach` | How to do it, when not obvious from the mirror |
| `verify` | Exact commands that prove the stream (headless first) |
| `out_of_scope` | Extra exclusions beyond other streams' `owns` |
| `notes` | Gotchas specific to this stream |
| `continuation` | Filled when re-dispatching: what's done, what's left, what changed in the prompt |
