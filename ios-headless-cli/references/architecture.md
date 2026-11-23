# Architecture: the headless core

## Modules

```
Packages/AppCore/
├── Package.swift                     platforms: iOS 26, macOS 15
├── Sources/
│   ├── AppCore/                      linked into the app; Foundation + Observation only
│   │   ├── Headless/                 HeadlessViewModel protocol, Effect (copy as-is)
│   │   ├── Domain/                   entities, repository/service protocols, DomainError
│   │   ├── Navigation/               Router<Route> (no SwiftUI)
│   │   ├── Features/<Feature>/       <Feature>Flow (+Route, +Screen), one folder per screen VM
│   │   └── AppRoot.swift             tabs, flows, deep links, Dependencies
│   ├── AppCoreIntrospection/         never imported by the app
│   │   ├── Runtime/                  IntrospectionNode, IntrospectionAction, Driver, JSON (copy as-is)
│   │   └── <Type>+Introspection.swift   one per view model, flow, navigator
│   ├── AppCoreFixtures/              never imported by the app
│   │   ├── Fixtures.swift            FixtureSet (named) + fixture services
│   │   ├── NetworkGuard.swift
│   │   └── HeadlessHost.swift        headless composition root + BehaviorSession
│   └── app-cli/                      main.swift + CLI.swift
└── Tests/BehaviorTests/              Swift Testing journeys through the Driver
```

Dependencies: `AppCore` ← `AppCoreIntrospection` ← `AppCoreFixtures` ← `app-cli`, `BehaviorTests`. The iOS app depends on `AppCore` only. Live service implementations (`LiveItemRepository` over URLSession, Keychain stores) can live in the app target or in a separate `AppData` target the app links. Either way they implement protocols declared in `AppCore`.

**Where things go when the app already uses `ios-architecture`:** Domain moves into `AppCore/Domain` unchanged. Data stays out of Core: Core declares the protocols, and the app (or `AppData`) implements them. Feature view models move into `AppCore/Features`. Coordinators split in two (see "Navigation in Core"). DesignSystem and views stay in the app.

## The view model shape

```swift
@MainActor
@Observable
public final class OrdersViewModel: HeadlessViewModel {
    public struct State: Equatable, Encodable { … }          // everything the screen shows
    public enum Action: Sendable { case onAppear, refresh, select(id: Order.ID) }
    enum Message { case view(Action), loaded([Order]), failed(DomainError) }

    public private(set) var state = State()
    private let orders: any OrderRepository                  // services through the constructor
    private let onSelect: @MainActor (Order.ID) -> Void      // outputs to the flow

    @discardableResult
    public func send(_ action: Action) -> Task<Void, Never> { receive(.view(action)) }
    private func receive(_ message: Message) -> Task<Void, Never> { update(message).start(feeding: receive) }

    func update(_ message: Message) -> Effect<Message> {      // the only place state changes
        switch message {
        case .view(.onAppear):
            guard state.phase == .idle else { return .none }
            state.phase = .loading
            return .run { [orders] in
                do { return .loaded(try await orders.all()) }
                catch is CancellationError { return nil }
                catch { return .failed(error as? DomainError ?? .unexpected) }
            }
        …
        }
    }
}
```

- `State` is a struct, not the enum `ios-architecture` uses. Use a `phase` enum (`idle/loading/loaded/empty/failed`) inside it. Tools then always see the same keys, and the rows stay visible during a refresh.
- `State` is `Encodable`. A non-encodable value, such as an image, becomes something a user would describe: a URL, a name, `hasImage: true`.
- `Message` stays internal. It is where effect results re-enter `update`.
- `Effect.run` returns the next message, or `nil` to stop (for example on cancellation). `send` returns the task for the whole chain, so `.refreshable`, tests and the CLI can await it.
- Screens with no service can implement `send` directly with a switch and `return Task {}` (see `SettingsViewModel`).

### Converting an MVVM-C view model

| MVVM-C (`ios-architecture`) | headless shape |
|---|---|
| `enum State { case loading, loaded([Row]) … }` | `struct State { var phase; var rows; var errorMessage }` |
| `func load() async`, `func refresh() async`, `func select(_:)` | `enum Action { case onAppear, refresh, select(id:) }` + `send(_:)` |
| State assigned across several methods | One `update(_:)` switch; async work in `Effect.run` |
| `.task { await viewModel.load() }` | `.task { await viewModel.send(.onAppear).value }` |
| Outputs as closures (`onSelect`) | Unchanged: outputs stay closures the flow passes in |

Keep the tests the VM already has. Change their calls from `await vm.load()` to `await vm.send(.onAppear).value`.

## Introspection nodes

```swift
extension OrdersViewModel: Introspectable {
    public var introspection: IntrospectionNode {
        screenNode("Orders", actions: [
            .action("onAppear", "The screen appears") { self.send(.onAppear) },
            .action("refresh", "Pull to refresh") { self.send(.refresh) },
            .action("select", "Open an order", input: SelectOrderInput.self) { self.send(.select(id: $0.id)) },
        ])
    }
}
```

- `name` is a stable screen id. Tests and scenarios match on it, so rename it only with them.
- `title` is what an agent reads in `ls`. Write it as the user's gesture ("Pull to refresh", "Tap Buy").
- Inputs are `IntrospectionInput` structs (`Codable & Sendable`, with a `static example`). A bad payload fails at decoding with the example in the message, and never reaches the view model.
- Three rules: everything visible is in `state`, everything doable is in `actions`; no conditionals; only `send(_:)`.
- `headless.py node` generates screen nodes from `enum Action`. Hand-write container nodes.

## Tree, focus, lending

The app is a tree: `App` → selected tab's flow → the top route's screen. The `Driver` follows `child` links down to the deepest node, which is focused, because a user only interacts with the top of the stack. Containers lend actions to whatever is focused below them:

| Container | Lends | Child |
|---|---|---|
| `AppRoot` | `selectTab`, `openURL` | the selected tab's flow |
| `<Feature>Flow` | `back` (pop, or close a sheet) | `router.top`'s screen, else the root screen |
| Plain screen | nothing | none (or an embedded child screen) |

An action that is neither on the focused node nor lent by an ancestor is refused, with the list of what is available. The nearest definition of a name wins.

## Navigation in Core

An `ios-architecture` coordinator does two jobs: navigation (router, outputs) and view building (`some View`). Split them:

- **`<Feature>Flow` (Core):** owns `Router<Route>`, creates the root VM and the VMs for routes on screen (`screen(for: route) -> <Feature>Screen`, cached while the route is visible), wires outputs (`onSelect: { router.push(.detail(id)) }`), and handles deep-link entry points (`showItem(id:)`).
- **`<Feature>Screen` (Core):** an enum with one case per route, carrying that route's VM.
- **`<Feature>FlowView` (app):** `NavigationStack(path: $flow.router.path)` and `switch flow.screen(for: route) { case .detail(let vm): DetailView(viewModel: vm) }`. See `app-integration.md`.

The SwiftUI view and the CLI then share the same VM instance for a route, so what the CLI sees is what the screen shows.

Deep links run in Core: `AppRoot.open(url)` selects the tab and calls the flow's entry point. The app's `.onOpenURL { root.open($0) }` is one line, and `do openURL {...}` tests the same code.

## Platform services

Anything that needs UIKit or an entitlement becomes a protocol in `AppCore/Domain` (or `AppCore/Platform`):

```swift
public protocol SecureStore: Sendable { func token() async throws -> String?; func save(_ token: String) async throws }
public protocol PushRegistrar: Sendable { func requestAuthorization() async -> Bool }
public protocol Haptics: Sendable { func success() }              // view models may trigger them
```

The app implements them with Keychain, UNUserNotificationCenter and UIFeedbackGenerator. Fixtures implement them in memory and record calls, so a test can assert "haptic played" or "token saved".

## Concurrency

- View models, flows, routers, `AppRoot`, nodes and the `Driver` are `@MainActor`. Domain values and service protocols are `Sendable`.
- Fixture services are actors, so concurrent effects can't corrupt them.
- Slow work (decoding, sorting large lists) goes into `@concurrent` functions in services, not into `update`.
