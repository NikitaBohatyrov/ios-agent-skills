# Navigation: routes, coordinators, flows, deep links

Shared by MVVM-C and VIP. Templates: `templates/foundation/Core/Navigation/Router.swift`, `App/AppCoordinator.swift`, `App/RootView.swift`, `App/DeepLink.swift`, and each feature's `Coordinator`, `Route` and `FlowView`.

## The pieces

| Piece | Owns | Lives in |
|---|---|---|
| `Router<Route>` | `path: [Route]`, `sheet: Route?`, `cover: Route?` for one `NavigationStack` | `Core/Navigation/` |
| `<Feature>Route` | Every destination of a flow, as a `Hashable, Identifiable` enum with ID payloads | feature folder |
| `<Feature>Coordinator` | One router, flow decisions, the screen factory, outputs to the parent | feature folder |
| `<Feature>FlowView` | The `NavigationStack` + `.sheet(item:)` + `.fullScreenCover(item:)` bound to the router | feature folder |
| `AppCoordinator` | Top-level flow (onboarding/main), selected tab, child coordinators, deep links | `App/` |

Data-driven navigation means the UI is a function of these values. Push = append a route. Pop to root = clear the array. Deep link = set the array.

## Routes

```swift
nonisolated enum NotesRoute: Hashable, Identifiable, Sendable {
    case detail(Note.ID)
    case edit(Note.ID)
    case about
    var id: Self { self }
}
```

- Carry **identifiers**, not entities. The destination loads fresh data, the path stays tiny and `Hashable`, and the same route works from a tap, a deep link or restoration.
- The **coordinator** decides presentation (`push` vs `present` vs `presentFullScreen`). The same route can be pushed in one context and presented in another.
- `nonisolated` keeps `Hashable` usable by SwiftUI's navigation machinery under default `MainActor` isolation.

## Who may navigate

Only coordinators call the router. Screens report outputs; the coordinator maps them:

```swift
onSelect: { [weak self] id in self?.router.push(.detail(id)) }
onEdit:   { [weak self] id in self?.router.present(.edit(id)) }
onSaved:  { [weak self] _  in self?.router.dismiss() }
```

`@Environment(\.dismiss)` inside a modal is fine for a plain "Cancel" that has no flow meaning. Anything the flow cares about (saved, finished, signed out) goes through an output.

## Tabs

One coordinator and one `NavigationStack` per tab, created once in `AppCoordinator` so each tab keeps its stack when the user switches:

```swift
TabView(selection: $coordinator.selectedTab) {
    Tab("Notes", systemImage: "note.text", value: AppTab.notes) {
        NotesFlowView(coordinator: coordinator.notes)
    }
    Tab("Settings", systemImage: "gear", value: AppTab.settings) {
        SettingsFlowView(coordinator: coordinator.settings)
    }
}
```

Don't wrap a `TabView` in a `NavigationStack`. Each tab has its own.

## Flows inside flows

- **A modal flow** (onboarding steps, checkout, create-and-configure): give it its own coordinator and router. The parent presents it with a route whose factory case returns `<Child>FlowView(coordinator: child)`. Keep the child coordinator alive while presented (store it on the parent: `private var checkout: CheckoutCoordinator?`, set on present, cleared in the child's `onFinish`).
- **Pushing another feature's root onto your stack:** ask the parent through an output. If it happens often, the parent can pass a factory closure (`makeNoteView: (Note.ID) -> AnyView`) into the child's `Dependencies`. That keeps features unaware of each other at the cost of one `AnyView`.
- **Top-level flows** (launch → onboarding → main, or signed-out → signed-in): an enum on `AppCoordinator` that `RootView` switches on. Changing it replaces the whole hierarchy, which is what you want after sign-out.

## Deep links and universal links

1. Parse once at the edge into a `DeepLink` enum (`App/DeepLink.swift`). Unknown URLs return `nil`.
2. `RootView` calls `coordinator.handle(url)` from `.onOpenURL`. Universal links arrive the same way.
3. `AppCoordinator.handle` picks the flow and tab, then calls a child coordinator's entry point (`notes.showNote(id:)`), which resets its router: `router.reset(to: [.detail(id)])`.
4. Register the custom scheme (URL Types) and the domain (Associated Domains). Notification taps and Spotlight/App Intents should build a `DeepLink` too, so there is one routing path.

Test deep links by calling `DeepLink(url:)` and `AppCoordinator.handle(_:)` in unit tests, then asserting the selected tab and the child router's path.

## State restoration

If you want the app to reopen where it was, make routes `Codable` and persist the path per tab:

```swift
@SceneStorage("notes.path") private var savedPath: Data?
// on change of router.path: savedPath = try? JSONEncoder().encode(router.path)
// on appear: if let data = savedPath, let path = try? JSONDecoder().decode([NotesRoute].self, from: data) { router.reset(to: path) }
```

Because routes carry IDs, restored screens simply load their data again.

## Sheets and alerts

- **Sheets / covers:** routes on the router (`present`, `presentFullScreen`). Each modal gets a `NavigationStack` in the flow view.
- **Alerts and confirmation dialogs** belong to the screen, not the flow: the view model exposes an optional alert state (`var pendingDeletion: Row?`) and the view binds `.confirmationDialog`. If the answer changes the flow, the view model reports it as an output.
- **Popovers and inspectors:** screen-local `@State`, unless the flow needs to know.

## Common mistakes

| Mistake | Fix |
|---|---|
| `NavigationLink(destination: SomeView(...))` in screens | `Button` → view model intent → output → coordinator pushes a route |
| Several `isShowingX` booleans per screen | One optional route (`sheet: Route?`) on the router |
| One global router for the whole app | A router per `NavigationStack`, owned by that flow's coordinator |
| `AppRouter.shared` | Pass coordinators down; no singletons |
| Building view models inside `navigationDestination` closures in a view | Build them in the coordinator's `view(for:)` |
| Passing models in routes (`.detail(Note)`) | Pass `Note.ID` and load |
