---
name: ios-headless-cli
description: Manual-only - use only when the user explicitly asks for ios-headless-cli (for example /ios-headless-cli); never start or suggest it unprompted. Moves app logic into a macOS-buildable Swift core package so view models, navigation and journeys run from the command line and in Swift Testing without a simulator, with an app-cli (ls / do / expect) and a zero-network guard.
argument-hint: "[init | adopt <Feature> | node <ViewModel.swift> | check | test | explore]"
disable-model-invocation: true
---

# Headless app core and CLI (Swift 6, iOS 26+, macOS 15+ host)

> **Manual only.** Agents don't load this skill on their own. Start it with `/ios-headless-cli`, or by asking for it by name. Other skills may run the tests of a headless core the project *already* has, but they never set one up or migrate code into one.

**If a user can see it, it is in `state`. If a user can do it, it is an action. Then an agent can test it in milliseconds without rendering a pixel.**

Most screen bugs are logic bugs: wrong state after an action, wrong navigation, a missed error path. Finding them through the simulator costs a 1–5 min build, a launch and taps per try. This skill moves the app's logic into a plain Swift package that builds for iOS **and** macOS. `swift test` and `app-cli` then drive the real view models, flows and services on the Mac, with fixtures only at the edges. A journey test runs in about 10 ms, and an incremental build plus run takes seconds. The idea comes from Shopify's Reflex architecture (credited in `THIRD_PARTY.md`; not affiliated). Here it is Swift-only, with no cross-platform layer, and you adopt it one feature at a time.

The simulator still has a job: layout, visuals, accessibility and animation (`ios-sim-verify`). Everything else should be provable headlessly.

## Workflow

1. **Read the project.**
   - Is there already a core package? Look for `Packages/*/Package.swift` with `app-cli` or `*Introspection`, or `ARCHITECTURE.md` mentioning "headless". If there is, skip to step 4.
   - Run `python3 <skills>/ios-architecture/scripts/audit.py <app src>` to see the pattern in use. MVVM-C view models with no SwiftUI import move almost as they are.
   - Check the Swift version (`swift --version`, which needs 6.2+) and the Mac's macOS (15+).
2. **Create the core package** (new app, or the first time in an existing one):
   ```bash
   python3 <skills>/ios-headless-cli/scripts/headless.py init Packages/AppCore --name AppCore
   python3 <skills>/ios-headless-cli/scripts/headless.py test Packages/AppCore      # 5 example journeys pass
   python3 <skills>/ios-headless-cli/scripts/headless.py exec Packages/AppCore -- "ls" "do onAppear"
   ```
   Then a human (or Xcode MCP) adds it once: Xcode › File › Add Package Dependencies › Add Local › `Packages/AppCore`, and links the `AppCore` product to the app target. Never hand-edit `project.pbxproj`.
3. **Adopt one feature at a time** (`references/adoption.md`). Move its Domain types, repository protocols and view models into `AppCore`. Convert each view model to the headless shape. Split its coordinator into a Core `Flow` (navigation state plus view models) and a SwiftUI flow view that maps screens to views. Delete the `Items`/`Settings` example once a real feature works.
4. **Expose every screen.** For each view model, run `headless.py node <VM.swift> --out <Introspection dir> --module AppCore`, fill the `<#example#>` placeholders, and fix the action titles. Containers (flows, tabs) get hand-written nodes that lend `back` / `selectTab` (`references/architecture.md`).
5. **Lint the boundary:** `headless.py check <core sources> --introspection <introspection dir>`. Fix every error: a UIKit import or a view model without a node breaks the headless promise.
6. **Explore, then pin behaviour.** Drive the feature with `app-cli` (`references/cli.md`) until it does the right thing. Then write one Swift Testing journey per user flow (`references/testing.md`) and run `headless.py test`.
7. **Verify visuals separately**, only for screens whose layout changed, with `ios-sim-verify`.
8. **Report** (see Output).

## Pick by the job

| Job | Do | Read |
|---|---|---|
| New app, or first headless feature | `headless.py init`, then adopt one feature | `references/adoption.md` |
| Move an MVVM-C feature into Core | VM → headless shape, coordinator → Flow + flow view | `references/architecture.md`, `references/adoption.md` |
| Check a logic change or bug fix fast | `headless.py exec <pkg> -- "ls" "do …"`, or a scenario file | `references/cli.md` |
| Add regression coverage | A journey in `Tests/BehaviorTests`, fixtures via the constructor | `references/testing.md` |
| Wire the iOS app to Core views | `send(_:)` from SwiftUI, flow views, live services | `references/app-integration.md` |
| Reproduce a reported bug | Fixture set for the data + scenario that fails + fix + journey | `references/cli.md` → "Reproduce a bug" |

## The contract (short form)

- **AppCore** imports Foundation and Observation only. Platform capabilities (Keychain, push, biometrics, camera) are protocols declared in Core and implemented in the app target.
- **View models:** `@MainActor @Observable final class X: HeadlessViewModel` with `public private(set) var state: State` (Encodable, Equatable), `public enum Action`, an internal `enum Message { case view(Action), …results }`, and one `update(_ message) -> Effect<Message>`, the only place state changes. `send(_:)` returns the effect `Task`.
- **Navigation lives in Core.** Each flow owns a `Router<Route>` and creates the view models for the routes on screen. The SwiftUI side only maps `Screen` cases to views. Deep links are handled by `AppRoot.open(_:)`.
- **Introspection nodes** (in `AppCoreIntrospection`, never imported by the app) expose `name`, `state`, `actions`, `lends` and `child`. They have no conditionals and call nothing but `send(_:)` or a navigator method.
- **Fixtures** replace only the edges, are passed in through constructors, and come in named sets (`standard`, `empty`, `offline`, …). The network guard fails any real request.

## Defaults

- Package at `Packages/AppCore`. Products: `AppCore` (linked into the app) and `app-cli`. Platforms `.iOS(.v26), .macOS(.v15)`. Swift 6 language mode, no third-party dependencies.
- One `Driver` drives both the CLI and the tests, so a test reads like a CLI transcript.
- Action payloads carry identifiers and primitives (`{"id": "item-1"}`), never whole models.
- `expect` and `waitUntil` poll for at most 2 s with no fixed sleeps, and fail showing the last state.
- Commands: `headless.py test <pkg>` (short output, full log in `.build/agent-logs/`) and `headless.py exec <pkg> -- "<cmd>" …`.

## Rules

1. **No platform imports in Core, ever.** `headless.py check` enforces it. *Why:* one `import UIKit` and the package stops building on macOS, and every agent loses the fast loop at once. It is the hard part for humans, so let the script police it.
2. **Every view model has the same shape.** *Why:* agents copy a strict pattern reliably, nodes can be generated, and any screen can be driven without reading its code.
3. **`update(_:)` is the only place state changes.** Effects return messages and never assign state. *Why:* every transition is in one switch you can read, test and diff.
4. **Nodes are dumb.** No `if` in a node, and nothing but `send(_:)` or a navigator method. *Why:* a node with logic can hide the very bug the test should catch. Business rules belong in `update`.
5. **The app never imports the introspection or fixtures modules.** *Why:* deleting them must leave the app building and behaving the same, so they can't leak into release.
6. **Zero network in headless runs.** Every journey ends with `try session.finish()`. *Why:* a real request means a missing fixture, and it makes the test slow and flaky.
7. **Fixtures go in through constructors, never patched mid-test.** *Why:* each test states its whole world up front, and parallel tests can't interfere.
8. **Behaviour tests over unit tests for screens.** Keep unit tests for pure primitives (formatters, parsers, reducers with tricky maths). *Why:* journeys catch integration bugs between view model, flow and service that unit tests mock away.
9. **Don't fake rendering.** Layout, truncation, Dynamic Type, VoiceOver order and animations are checked on the simulator. *Why:* the headless layer proves logic, not pixels. Claiming otherwise ships broken UI.
10. **Accessibility and localisation still start in state.** User-facing strings, accessibility labels and values are produced in the view model (`String(localized:)`), so journeys can assert them. *Why:* it is the only place they can be tested without a screen.

## Output

When finished, tell the user:
- What moved into Core (features, view models, flows) and what stayed in the app target and why.
- Nodes added, with any hand-written container nodes.
- `headless.py check` result (errors left must be zero) and `headless.py test` result (tests, time).
- One example `app-cli` transcript for the feature (2–4 commands) that a teammate can paste.
- Manual steps still needed (Xcode local package link, live service implementations).

## Files

| Need | Read |
|---|---|
| Module layout, view model shape, Effect, nodes, tree/focus/lending, navigation in Core | `references/architecture.md` |
| New app vs existing app, step-by-step feature migration, Xcode wiring, CI | `references/adoption.md` |
| Behaviour journeys, fixtures, network guard, naming, what still needs the simulator | `references/testing.md` |
| `app-cli` commands, scenario files, agent exploration loop, reproducing bugs | `references/cli.md` |
| SwiftUI views over headless view models, flow views, composition root | `references/app-integration.md` |
| Working package (builds, 5 journeys pass): runtime, example feature, CLI, tests | `templates/AppCore/` |
| Scaffold, node generator, boundary lint, quiet test/exec | `scripts/headless.py` |
