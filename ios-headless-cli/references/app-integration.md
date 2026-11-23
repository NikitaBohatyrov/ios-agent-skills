# The iOS app on top of the core

The app target keeps SwiftUI views, the composition root with live services, and platform implementations. Views read `state` and call `send(_:)`. Nothing else.

## Screen views

```swift
import AppCore
import SwiftUI

struct ItemsListView: View {
    let viewModel: ItemsListViewModel

    var body: some View {
        content
            .task { await viewModel.send(.onAppear).value }
            .refreshable { await viewModel.send(.refresh).value }      // spinner until effects finish
    }

    @ViewBuilder private var content: some View {
        switch viewModel.state.phase {
        case .idle, .loading:
            ProgressView()
        case .empty:
            ContentUnavailableView("No items", systemImage: "tray")
        case .failed:
            ContentUnavailableView {
                Label("Couldn't load", systemImage: "wifi.exclamationmark")
            } description: {
                Text(viewModel.state.errorMessage ?? "")
            } actions: {
                Button("Try again") { viewModel.send(.refresh) }
            }
        case .loaded:
            List(viewModel.state.rows) { row in
                Button(row.title) { viewModel.send(.select(id: row.id)) }
                    .accessibilityValue(row.isFavorite ? Text("Favourite") : Text(""))
            }
        }
    }
}
```

`.task` awaits the effect task but doesn't cancel it when the view disappears. If a load must stop when the screen goes away, add `case onDisappear` and cancel stored tasks in the view model.

### Text fields and toggles

Bind through actions, so typing is testable (`do setQuery {"value":"milk"}`):

```swift
TextField("Search", text: Binding(
    get: { viewModel.state.query },
    set: { viewModel.send(.setQuery($0)) }
))
Toggle("Notifications", isOn: Binding(
    get: { viewModel.state.notificationsEnabled },
    set: { viewModel.send(.setNotifications(enabled: $0)) }
))
```

Debouncing belongs in `update` (an effect that sleeps on an injected clock), not in the view.

## Flow views

```swift
struct ItemsFlowView: View {
    let flow: ItemsFlow

    var body: some View {
        @Bindable var router = flow.router       // router is a `let` on the flow; bind it locally
        NavigationStack(path: $router.path) {
            ItemsListView(viewModel: flow.list)
                .navigationDestination(for: ItemsRoute.self) { route in
                    destination(for: route)
                }
        }
        .sheet(item: $router.sheet) { route in destination(for: route) }
    }

    @ViewBuilder private func destination(for route: ItemsRoute) -> some View {
        switch flow.screen(for: route) {
        case .detail(let viewModel): ItemDetailView(viewModel: viewModel)
        }
    }
}
```

The snippets in this file compile for the iOS Simulator against the template package (checked with Xcode 27.2).

## Root and composition

```swift
@main
struct MyApp: App {
    @State private var root = AppRoot(dependencies: .live())

    var body: some Scene {
        WindowGroup {
            RootView(root: root)
                .onOpenURL { root.open($0) }
        }
    }
}

extension AppRoot.Dependencies {
    @MainActor static func live() -> Self {
        Self(itemRepository: LiveItemRepository(session: .shared))
    }
}

struct RootView: View {
    @Bindable var root: AppRoot

    var body: some View {
        TabView(selection: $root.selectedTab) {
            Tab("Items", systemImage: "list.bullet", value: AppRoot.Tab.items) { ItemsFlowView(flow: root.items) }
            Tab("Settings", systemImage: "gear", value: AppRoot.Tab.settings) { SettingsView(viewModel: root.settings) }
        }
    }
}
```

## Previews and DEBUG launches

Previews build view models with fixture-like mocks. Mocks used by previews live in the app target's `PreviewSupport/` (`#if DEBUG`), because the app must not import `AppCoreFixtures`. Small duplicates are fine. Alternatively, put preview mocks in a separate `AppCorePreviewSupport` library that only DEBUG builds link.

`ios-sim-verify`'s `DebugLaunch` (`-screen Name -mock YES`) keeps working: register screens by constructing their view models with mock services.

## Optional: driving the real app

Shopify also runs a small socket server inside DEBUG builds, so the same `ls`/`do` protocol drives the running simulator app. That covers the rare case where you need real platform services. The `Driver` is host-agnostic, so a DEBUG-only `IntrospectionServer` can wrap `Driver(root: root)` behind a local socket. Add it only when a team needs it: the headless path covers logic, and `ios-sim-verify` covers visuals.
