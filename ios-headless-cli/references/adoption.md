# Adoption: new app or existing app, one feature at a time

## New app

1. Xcode: File › New › Project › iOS App (SwiftUI, Swift Testing).
2. `headless.py init Packages/AppCore --name AppCore`, then `headless.py test Packages/AppCore`.
3. Xcode: File › Add Package Dependencies › Add Local › `Packages/AppCore`. Link the `AppCore` product to the app target. A human does this once (or Xcode MCP). Never edit `project.pbxproj` by hand.
4. In the app: build `AppRoot` with live dependencies in the `@main` app and show `RootView(root:)` (`app-integration.md`).
5. Replace the `Items`/`Settings` example with the first real feature, following "Move a feature" below. Delete the example's nodes, fixtures and journeys at the same time, and update `AppRoot` and `HeadlessHost`.
6. If the project uses `ios-architecture`, add a line to `ARCHITECTURE.md`: *"Logic lives in Packages/AppCore (headless). Views, live services and platform code stay in the app target. See ios-headless-cli."*

## Existing app

Don't migrate everything. Pick the feature where slow verification hurts most: a lot of logic, many states, bugs that need taps to reproduce.

### Move a feature

1. **Inventory.** List the feature's view models, the Domain types and protocols they use, and anything they import from the app target. `grep -n "^import" Features/Orders -r` shows the platform imports to remove.
2. **Domain first.** Move entities and repository/service protocols into `AppCore/Domain`. Make types and members the app uses `public`. If other features use them too, they move once, and both features keep compiling against `AppCore`.
3. **Break platform ties.** Each UIKit or entitlement dependency becomes a protocol (`architecture.md` → Platform services). Keep the live implementation in the app target.
4. **Convert the view models** to the headless shape (`architecture.md` → Converting). Keep behaviour identical. Port the existing VM tests by changing calls to `send(...)`.
5. **Split the coordinator** into `<Feature>Flow` (Core) and `<Feature>FlowView` (app).
6. **Wire the app.** The app's composition root creates the flow with live dependencies. The old coordinator's call sites now use the flow.
7. **Nodes:** `headless.py node` for each VM, plus a hand-written node for the flow. Add the flow as a child of `AppRoot`'s node, or temporarily of a `FeatureRoot` node if `AppRoot` isn't in Core yet (see below).
8. **Fixtures and journeys:** a `FixtureSet` with the data the feature needs, the fixture services, then 3–6 journeys (happy path, empty, failure, edge rule).
9. **Lint and test:** `headless.py check` (zero errors), `headless.py test`, then build the app and smoke-test the feature once on the simulator.

### When AppRoot isn't in Core yet

Early on, the app's tab bar and root coordinator may still live in the app target. Give the CLI a temporary root that holds just the migrated flows:

```swift
@MainActor public final class HeadlessRoot { public let orders: OrdersFlow; … }
extension HeadlessRoot: Introspectable { … child: { self.orders.introspection } }
```

Move the real root into Core once two or three features are in. Then `selectTab` and deep links become testable.

### Common snags

| Snag | Fix |
|---|---|
| VM uses `UIImage` / `Color` | State exposes a URL, an asset name or a semantic token (`.warning`). The view maps it to a colour or image. |
| VM uses `UIApplication.shared.open` | `URLOpener` protocol in Core, implemented in the app. The fixture records the URL. |
| VM reads `UserDefaults.standard` directly | A `SettingsStore` protocol. The fixture keeps values in memory. |
| `@AppStorage` / `@Environment` in VM logic | Move the value into state and inject the store. |
| A singleton (`Analytics.shared`) | Protocol plus constructor injection. The fixture records events, which tests can assert. |
| `#if os(iOS)` in logic | Remove it. If behaviour truly differs, inject a capability instead. |
| Huge VM | Split it while moving it: headless tests make the split safe. |
| Default actor isolation is `MainActor` in the app target | Core is nonisolated by default. Mark UI types `@MainActor` explicitly (the templates already do). |

## Several packages

Big apps often have many feature packages already. Then:

- Put `Headless/` (two files) and `Navigation/Router.swift` in a small `CoreKit` package every feature depends on.
- Put the introspection `Runtime/` in a `CoreKitIntrospection` package.
- Each feature package gets its own `<Feature>Introspection` target, fixtures and journeys.
- One `app-cli` executable target depends on all the `*Introspection` and fixture targets and builds the headless root.

Each package still has to build for macOS: add `.macOS(.v15)` to its platforms.

## CI

```bash
swift test --package-path Packages/AppCore --parallel        # no simulator; runs on any macOS runner
swift run --package-path Packages/AppCore app-cli run Scenarios/smoke.scenario
python3 <skills>/ios-headless-cli/scripts/headless.py check Packages/AppCore/Sources/AppCore \
  --introspection Packages/AppCore/Sources/AppCoreIntrospection
```

Run these before the simulator test job. They fail in seconds, so the slow job only runs on green logic.
