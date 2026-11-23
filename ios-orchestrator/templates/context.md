# Context pack: {{RUN}}

Shared by every agent in this run. Agents read this **instead of exploring the repo**, so each fact here saves every agent the same search. Be concrete: paths, signatures, commands. Keep it under ~250 lines.

## Repo map (only what this feature touches or mirrors)

| Path | What it is |
|---|---|
| <fill> | |

## Conventions

- Architecture: <fill: pattern (MVVM-C / VIP / headless core), layers, where files go, from ARCHITECTURE.md>
- Dependency injection: <fill: where live/mock implementations are registered>
- Navigation: <fill: coordinators/flows, routes, deep links>
- Tests: <fill: framework, location, naming, fixtures/mocks to reuse>
- Strings, assets, design tokens: <fill>

## Key types and signatures

```swift
// <fill: the protocols, models and functions the streams call or implement, copied verbatim>
```

## Reference implementations to mirror

- <fill: "new screen like Features/Orders/List/*", "repository like Data/Repositories/LiveCartRepository.swift">

## Commands

- Build: <fill>
- Test (fast): <fill: headless core / touched suite>
- Gate: `python3 <skills>/ios-review-loop/scripts/gate.py`
- Run a screen: <fill: ios-sim-verify `-screen Name -mock YES`, or app-cli>

## Gotchas

- <fill: from learnings.md and recon: slow targets, flaky tests, generated files, files not to touch>
