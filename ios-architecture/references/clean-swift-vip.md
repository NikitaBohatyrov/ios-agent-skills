# Clean Swift (VIP) on SwiftUI

Clean Swift (Raymond Law) splits each screen ("scene") into a one-way cycle: **V**iew → **I**nteractor → **P**resenter → back to the view, plus a Router for navigation and a Configurator that wires it all. Every boundary passes a plain value (Request, Response, ViewModel), so each step is testable on its own.

Templates: `templates/vip/Features/Example/` (list scene with router, detail scene without one, coordinator, route, flow view) and `templates/vip/Tests/`.

## The cycle

```
         Request                 Response                ViewModel
View ─────────────► Interactor ─────────────► Presenter ─────────────► Store ──► View re-renders
 │                     │ calls use cases           formats, localizes      @Observable
 │                     │ keeps business state      (weak → Store)
 └──► Router ──► closures from the feature coordinator ──► Router<Route> push / present
```

| Part | Job | Talks to | Must not |
|---|---|---|---|
| `<Scene>View` | Render `store`, send requests on user events and `.task` | `interactor`, `router`, `store` (read) | Format, call presenter, call use cases |
| `<Scene>Interactor` (`BusinessLogic`, `DataStore`) | Business logic, calls use cases/repositories (the "worker" role), keeps business state | `presenter` | Format, import SwiftUI, touch the store |
| `<Scene>Presenter` (`PresentationLogic`) | Response → ViewModel: strings, dates, localized messages, row models | `display` (weak) | Call the interactor or use cases |
| `<Scene>Store` (`DisplayLogic`) | `@Observable` display state the view reads | nobody | Logic beyond assigning |
| `<Scene>Router` (`RoutingLogic`) | Turn "go to detail" into the flow's navigation | Closures from the coordinator | Know the stack, other scenes or features |
| `<Scene>Models` | `enum <Scene> { enum <UseCase> { struct Request, Response, ViewModel } }` | | Hold behaviour |
| `<Scene>Configurator` | Build and wire one cycle into `<Scene>Scene` | All parts | Be called by anything but the coordinator |

## SwiftUI adaptations (and why)

Classic Clean Swift is UIKit: the view controller implements `DisplayLogic` and owns the interactor and router; segues pass data through `DataStore`s. In SwiftUI:

1. **An `@Observable` store replaces the view controller as `DisplayLogic`.** The presenter writes to the store; SwiftUI re-renders whatever reads it. The view stays a struct.
2. **`<Scene>Scene` holds the cycle, and the view keeps it in `@State`.** SwiftUI can rebuild a view's struct many times. If the view held `let interactor` and the configurator ran again, a fresh presenter would point at a store no view observes, and updates would silently vanish. Building the scene once and keeping it in `@State` keeps the presenter's weak `display` pointing at the store being rendered.
3. **Routing goes through the feature coordinator.** The scene's router holds closures (`showDetail`, `showAbout`) that the coordinator supplies. VIP keeps its Router; the coordinator keeps owning `Router<Route>` and the `NavigationStack`, exactly like MVVM-C.
4. **Data passing uses route values, not data stores.** Navigation is value-based (`.detail(id)`), so the destination's configurator receives the ID and its interactor loads what it needs. Keep `DataStore` for state the scene itself reuses (current items, a draft), and keep it small.
5. **Workers are use cases.** With Domain in place, the Clean Swift "worker" is a use case or repository protocol injected into the interactor. Add a scene-specific `<Scene>Worker` only for logic no other scene will reuse and that is too big for the interactor.
6. **Everything in the cycle is `@MainActor`.** The interactor `await`s use cases (which hop off the main actor where they need to) and presents on the main actor. No `DispatchQueue.main.async`.

## Ownership (no retain cycles)

```
@State in View ──► Scene ──► Store
                     ├────► Interactor ──► Presenter ──weak──► Store
                     └────► Router ──► closures ──[weak self]──► Coordinator ──► Router<Route>
```

Only the presenter → store link is weak. The coordinator's closures capture `[weak self]`.

## Adding a use case to a scene

1. In `<Scene>Models`, add `enum Delete { struct Request { let id }; struct Response { … }; struct ViewModel { … } }`.
2. Interactor: `func delete(request: <Scene>.Delete.Request) async` → calls the use case → `presenter.presentDelete(response:)`.
3. Presenter: `func presentDelete(response:)` → `display?.displayDelete(viewModel:)`.
4. Store: `func displayDelete(viewModel:)` updates observable state.
5. View: call `scene.interactor.delete(request: .init(id: row.id))`.
6. Tests: interactor with a presenter spy, presenter with a display spy.

Each use case adds a method per protocol. That ceremony is the price of strict boundaries; if a screen has many trivial use cases, MVVM-C is the better fit for that app.

## Scene without navigation or without logic

- **No navigation:** skip the router (the detail template does this). Add it when the scene first needs to go somewhere.
- **No business logic:** use a plain view, as in MVVM-C. VIP for a static screen is pure overhead.

## Choosing VIP deliberately

Pick VIP when the team already knows it, when screens carry heavy business and presentation logic that must be unit-tested in isolation (finance, health, compliance), or when many developers need one rigid, uniform template. Otherwise MVVM-C gives the same layering and testability with about half the files. Don't mix both inside one feature; if an app mixes them, record which features use which in `ARCHITECTURE.md`.
