# Behaviour testing without a simulator

## The shape of the suite: a trophy, not a pyramid

| Layer | What | Where | Share |
|---|---|---|---|
| Unit | Pure primitives: formatters, parsers, pagination maths, price rules | `Tests/<Target>Tests` (Swift Testing) | small |
| **Behaviour** | Journeys through real VMs, flows, navigation and services, with fixtures at the edges | `Tests/BehaviorTests` via `Driver` | **most** |
| Simulator | Layout, visuals, Dynamic Type, VoiceOver, animation, platform services | `ios-sim-verify`, a few UI tests | thin |

## A journey

```swift
@MainActor
@Suite("Orders journeys")
struct OrdersJourneyTests {
    @Test("Reorder a past order from the detail screen")
    func reorder() async throws {
        let session = BehaviorSession(fixtures: .withPastOrders)
        let driver = session.driver

        try await driver.perform("onAppear")
        try await driver.perform("select", SelectOrderInput(id: "order-7"))
        try await driver.expectScreen("OrderDetail")
        try await driver.perform("onAppear")
        try await driver.perform("reorder")

        let cart = try driver.focused(as: CartViewModel.self)
        #expect(cart.state.lines.map(\.title) == ["Coffee", "Milk"])
        try session.finish()                       // fails if anything touched the network
    }
}
```

- **One test per journey.** Fold the steps a user takes into one test, and assert along the way. Split a test only when the fixtures differ (offline, empty, expired session).
- **Assert like a user would see it.** Use typed state (`driver.focused(as:)`) for rich checks, and `driver.value(at: "/rows#count")` for quick ones.
- **Name tests as outcomes:** "Reorder a past order from the detail screen", not `testReorder`.
- **End with `try session.finish()`.**

## Fixtures

- A `FixtureSet` is a value with a name, canned data and failure switches. Add named sets (`standard`, `empty`, `offline`, `expiredSession`, `withPastOrders`) instead of tweaking one set per test.
- Fixture services are actors implementing the Core protocols. Make them record calls (`savedTokens`, `trackedEvents`, `openedURLs`) so side effects are assertable.
- Fixtures are constructor arguments of `HeadlessHost.makeApp`. Never swap a service mid-test.
- Large fixtures are fine. Keep JSON payloads in `Sources/AppCoreFixtures/Resources/*.json` (add `resources: [.process("Resources")]` to the target) when they mirror real API responses. Decode them with the same DTO mapping the live repository uses.

## Zero network

`BehaviorSession` installs `NetworkGuard`, which fails any `URLSession.shared` request and any session built from `NetworkGuard.configuration`. `finish()` throws if anything was attempted, even if the app recovered. Live services should take their `URLSession` through the initialiser, so the guard can't be bypassed through a private session.

## Time and randomness

Inject a clock (`any Clock<Duration>`), a `now: () -> Date` and a random source wherever logic depends on them. Fixtures pass fixed values. Never `Task.sleep` in a test: the `Driver` polls (`expectScreen`, `expectValue`, `waitUntil`, at most 2 s) and fails with the last state.

## Failure messages are for agents

Every failure names the screen, the action or expectation, and the actual state:

```
'toggleFavorite' is not available on ItemsList. Available: onAppear, refresh, select, back, selectTab, openURL
Timed out waiting for /rows#count == 9 on ItemsList (actual: 0). Last state: {"phase":"idle","rows":[]}
Action 'select' got an invalid payload (missing key 'id'). Expected e.g. {"id":"item-1"}
```

An agent can fix the test or the code from that line alone. Keep custom errors in the same style.

## Running

```bash
python3 <skills>/ios-headless-cli/scripts/headless.py test Packages/AppCore            # failures + summary only
python3 <skills>/ios-headless-cli/scripts/headless.py test Packages/AppCore --filter Orders
swift test --package-path Packages/AppCore --parallel                                   # CI
```

Typical numbers: a journey runs in under 10 ms, and an incremental build plus test run takes 3–10 s on an M-series Mac. Compare 1–5 min for an Xcode simulator build plus launch.

## What still needs the simulator

- Layout, truncation, safe areas, keyboard avoidance, Dynamic Type sizes, dark mode (`ios-sim-verify`, `ios-localization`'s matrix).
- VoiceOver order and rotor behaviour (labels and values themselves can be asserted from state).
- Animations and gestures (`ios-animation`).
- Real platform services: push delivery, Keychain access groups, camera, StoreKit.

Write those checks only for the screens whose UI changed. Logic regressions are already covered headlessly.
