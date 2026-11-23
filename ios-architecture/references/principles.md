# Principles

The rules behind the layout. Use them to decide cases the templates don't cover.

## The dependency rule

Source code dependencies point inward, toward the business rules.

```
        App (composition root) ─────────────── knows everything, decides nothing
          │
   ┌──────┴───────────┐
Features            Data
 (UI + presentation)  (network, persistence)
   │                   │
   └──────► Domain ◄───┘     entities · repository protocols · use cases
```

- **Domain** depends on nothing but Foundation. It defines what the app needs (`NoteRepository`) and what it means (`Note`, `FetchNotesUseCase`).
- **Data** implements Domain's protocols. It knows HTTP, JSON, SwiftData and Keychain, and translates them into entities and `DomainError`.
- **Features** use Domain through protocols they receive. They never construct a `Live…` type.
- **App** wires concrete Data into Features. It is the only place that knows both.

Why it pays off: you can test every rule without a network, swap the backend or the database by touching Data only, and preview every screen with mocks.

## SOLID, the Swift way

| Principle | What it looks like here | Smell when broken |
|---|---|---|
| **Single responsibility** | View = layout. View model / presenter = presentation. Use case = one rule. Repository = one data source. Coordinator = one flow. | A view that formats dates and calls the API. A "Manager" that does five jobs. |
| **Open/closed** | New screens are new files and a new route case; existing screens don't change. New data sources are new repository implementations. | Every feature edits the same giant `switch` or the same god object. |
| **Liskov** | `MockNoteRepository` and `LiveNoteRepository` behave the same at the protocol level: same errors, same ordering guarantees. | Code that checks `if repository is LiveNoteRepository`. |
| **Interface segregation** | Each coordinator declares a small `Dependencies` struct with only what its screens use. Repository protocols stay small (split read and write if consumers differ). | Passing the whole `AppContainer` into a screen. A 20-method protocol that every mock must stub. |
| **Dependency inversion** | Domain owns the protocol; Data conforms. Features depend on the protocol. | Domain importing a Data type; a view model creating `URLSession`. |

## Protocols: where, and where not

Add a protocol at a **boundary with more than one implementation**: repositories, transports, clocks, analytics, key-value storage, anything with live and mock versions. Don't add one for view models, coordinators, entities or use cases. You never swap those, and a protocol per type doubles the files and hides the code from "Jump to Definition".

VIP is the exception by design: its `BusinessLogic`, `PresentationLogic`, `DisplayLogic` and `RoutingLogic` protocols are the seams its tests use.

## Value types and immutability

- Entities, DTOs, routes and screen states are `struct`s and `enum`s.
- Use `let` unless something really changes. Expose `private(set) var` for observable state.
- Model screen state as one enum (`loading / loaded / empty / failed`) instead of booleans that can contradict each other (`isLoading && error != nil`).
- Routes carry identifiers, not models. They stay `Hashable`, cheap and restorable.

## Concurrency by layer (Swift 6, Xcode 26)

New Xcode 26 app targets set **default actor isolation = MainActor** and turn on **Approachable Concurrency**. Unannotated code runs on the main actor; `nonisolated async` functions run on the caller's actor; `@concurrent` functions always run off the main actor. New Swift packages keep `nonisolated` as the default unless they opt in with `.defaultIsolation(MainActor.self)`.

| Layer | Isolation | Why |
|---|---|---|
| Views, view models, coordinators, routers, VIP interactors/presenters/stores | `@MainActor` (written explicitly, so the code is correct whatever the target setting) | They drive UI state. |
| Domain entities, repository protocols, use cases, `DomainError` | `nonisolated`, `Sendable` | They cross actors; a main-actor entity can't be decoded or used in background work. |
| Data: DTOs, API client, repositories | `nonisolated`, `Sendable`; `@concurrent` on slow functions; `actor` for mutable caches | Decoding and I/O must not block the main actor. |
| Mocks in PreviewSupport | `nonisolated`, `Sendable` | They conform to the same Domain protocols. |

Rules of thumb:
- If a type's conformance (`Codable`, `Hashable`) is used off the main actor, the type must be `nonisolated`. Under default `MainActor` isolation, conformances of main-actor types are isolated and can't cross actors.
- Mark heavy work `@concurrent` at the lowest level (the API client's `send`, an image decoder), not in view models.
- Start async work from `.task` in the view, so it's cancelled when the view disappears. Treat `CancellationError` as "nothing to show", not as a failure.
- Never block the main actor waiting for a result (`DispatchSemaphore`, `Task.wait`-style helpers).

## Error flow

`URLError` / HTTP status / `DecodingError` → mapped in Data → `DomainError` → presentation turns it into a localized message → the view shows it in its failed state with a retry. Cancellation passes through as `CancellationError` and is ignored. Never show `error.localizedDescription` from a transport error to users.

## Anti-patterns to refuse

| Anti-pattern | Instead |
|---|---|
| Massive View: networking, formatting and navigation in `body` | View + view model (or VIP scene) + coordinator |
| Massive ViewModel: 600 lines, 10 dependencies | Extract use cases; split the screen; move formatting into small helpers |
| `Manager`/`Helper`/`Utils` dumping grounds | Name the job: `SyncNotesUseCase`, `NoteCache`, `Date+Relative` |
| Singletons (`APIService.shared`) used from screens | Inject through `AppContainer` → `Dependencies` → init |
| Feature A importing Feature B's view or view model | Output closure to the parent coordinator; shared code moves down a layer |
| View models holding `NavigationPath` or calling `router.push` | Output closures; the coordinator owns the router |
| DTOs (`Codable` wire models) used in views | Map to entities in Data |
| Booleans for state (`isLoading`, `hasError`, `isEmpty`) | One state enum |
| A protocol for every class | Protocols at boundaries only |
| Business rules inside `#Preview` or test helpers | Rules live in Domain, previews only configure mocks |
| `Task { }` in `init`, work in `init` | `.task { await viewModel.load() }` |
| Big-bang re-architecture of an existing app | Strangler: new code in the new layout, move old code when you touch it |

## Accessibility and performance are architectural

- **Accessibility:** user-facing strings (including accessibility labels, values and hints) come from the presentation layer, localized with `String(localized:)`, so they're tested with the logic. DesignSystem components handle Dynamic Type, contrast and traits once for everyone. Every screen's loading, empty and failed states are real, readable views (`ContentUnavailableView`), not blank space.
- **Performance:** `@Observable` tracks the properties a view reads, so keep screen state in focused properties and pass child views plain values. Build view models in the coordinator (root ones once, as coordinator properties; destinations in `view(for:)`, kept by `@State`), never inside a view's `body`, and keep their `init` free of work. Use stable `Identifiable` IDs for lists. Keep decoding and mapping off the main actor. Modularize when build times hurt, not before.

## Sources worth knowing

- Robert C. Martin, *Clean Architecture*: the dependency rule and use cases.
- Apple WWDC22 "The SwiftUI cookbook for navigation": data-driven `NavigationStack`, typed paths, restoration.
- Apple WWDC23 "Discover Observation in SwiftUI": `@Observable`, `@State`, `@Bindable`.
- Apple WWDC25 "Embracing Swift concurrency": default main-actor isolation, `@concurrent`.
- Raymond Law, Clean Swift (clean-swift.com): the VIP cycle and its templates.
