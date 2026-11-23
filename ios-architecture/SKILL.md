---
name: ios-architecture
description: Structure SwiftUI apps - MVVM-C (default) or VIP screens on Domain / Data / Features layers, coordinators, typed routes, deep links and a composition root, with scaffold and audit scripts. Use when structuring a new app, adding a feature, screen or flow, deciding where code belongs, wiring navigation or dependencies, splitting a massive view model, or modularising. Tooling and agent setup belong to ios-project-setup.
argument-hint: "[new | feature <Name> | screen <Name> | audit | migrate]"
---

# iOS Architecture: MVVM-C and Clean Swift (SwiftUI, iOS 26+)

**Dependencies point inward. Navigation lives in coordinators. Every type has one reason to change.**

Good architecture here means a newcomer (human or agent) can guess where any file lives, a screen can be built and previewed with mock data on its own, business rules are tested without UI, and a feature can be deleted by deleting one folder. This skill gives one layout and two screen patterns that share everything except the inside of a screen.

## Workflow

1. **Read the project first.**
   - Look for `ARCHITECTURE.md` at the repo root. If it exists, it wins over this skill's defaults. Follow it, and update it when a decision changes.
   - Run `python3 <skills>/ios-architecture/scripts/audit.py <app source folder>`. It reports the layout it detects, the pattern in use (VIP files, view models, coordinators) and any layer violations.
   - Check the deployment target, Swift language mode, and whether default actor isolation is `MainActor` (new Xcode 26 app targets turn it on). See `references/principles.md` → Concurrency by layer.
   - Check whether the app folder is a synchronised folder (Xcode 16+). If it isn't, new files must be added to the target in Xcode, not just written to disk.
2. **Pick the mode.**
   - **New project** → step 3.
   - **New feature or screen** in a project that already follows a pattern → step 4, with the project's pattern.
   - **Existing project with a different or no structure** → `references/existing-projects.md`. Never restructure the whole app in one go.
3. **New project.** Choose the pattern (table below), then:
   ```bash
   python3 <skills>/ios-architecture/scripts/scaffold.py project <AppSourceDir> \
     --module MyApp --feature Home --entity Note --pattern mvvmc [--tests <TestsDir>]
   ```
   This writes the foundation (composition root, app coordinator, router, Domain, Data, preview mocks), a first working feature and its tests, and `ARCHITECTURE.md` at the repo root. It never overwrites a file (it writes `<file>.new`). Then add the `@main` snippet it prints, build, and run the tests.
4. **Add a feature or a screen.**
   ```bash
   python3 <skills>/ios-architecture/scripts/scaffold.py feature Orders --entity Order --pattern mvvmc --src <AppSourceDir> [--with-domain]
   python3 <skills>/ios-architecture/scripts/scaffold.py screen OrderEdit --feature Orders --entity Order --pattern mvvmc --src <AppSourceDir>
   ```
   Follow the wire-up steps it prints: dependencies in `AppContainer`, a route case, a factory case in the coordinator, and where the parent flow shows the feature.
5. **Build inside the boundaries.** Read only the references you need:
   - Screen internals: `references/mvvm-c.md` or `references/clean-swift-vip.md`.
   - Flows, tabs, sheets, deep links: `references/navigation.md`.
   - Dependencies and mocks: `references/dependency-injection.md`.
   - Splitting into packages: `references/modularization.md`.
6. **Verify.** Build, run the tests (`references/testing.md`), and re-run `audit.py` until it reports no errors. Walk `references/quality-checklist.md` for anything bigger than a screen.
7. **Report** (see Output).

## Pick the screen pattern

One pattern per app. In an existing app, use the one it already has.

| Situation | Pattern | Why |
|---|---|---|
| Default for SwiftUI apps, solo devs, prototypes, most product teams | **MVVM-C** | Least ceremony. One `@Observable` view model per screen, a coordinator per flow. |
| Team already uses Clean Swift, or wants strict, uniform, highly testable scenes | **Clean Swift (VIP)** | Each boundary (Request → Response → ViewModel) is a value you can test. Costs about 7 files per scene. |
| Screen with no logic (static info, a settings toggle backed by one value) | **Plain view**, no VM or scene | A view model that only forwards adds a file and nothing else. |
| Shared logic that several screens use (pricing, validation, sync rules) | **Use case** in `Domain/UseCases/` | Keeps it out of every view model or interactor that needs it. |

Both patterns use the same layers, the same `Router` and coordinators, the same composition root and the same mocks. Only the inside of a screen differs.

## The layout

```
<App>/                         app target (synchronised folder)
├── App/                       composition root: @main, AppContainer, AppCoordinator, RootView, DeepLink
├── Core/                      feature-agnostic plumbing: Navigation/Router, Extensions, Logging, Utilities
├── Domain/                    pure Swift business layer: no SwiftUI, UIKit, networking or persistence
│   ├── Entities/              value types the app reasons about (Note, Order)
│   ├── Repositories/          protocols only (NoteRepository)
│   ├── UseCases/              one business operation each (FetchNotesUseCase)
│   └── DomainError.swift
├── Data/                      implementations of Domain protocols
│   ├── Network/               APIClient, Endpoint, transport, error mapping
│   ├── DTOs/                  Codable wire models + mapping to entities
│   ├── Persistence/           SwiftData / Core Data / Keychain / UserDefaults stores
│   └── Repositories/          LiveNoteRepository
├── Features/
│   └── <Feature>/
│       ├── <Feature>Coordinator.swift   flow + factory (+ Dependencies)
│       ├── <Feature>Route.swift
│       ├── <Feature>FlowView.swift      NavigationStack bound to the router
│       └── <Screen>/                    MVVM-C: <Screen>View + <Screen>ViewModel (+ Components/)
│                                        VIP: View, Interactor, Presenter, Store, Router, Models, Configurator
├── DesignSystem/              tokens and reusable components; no feature logic
├── PreviewSupport/            #if DEBUG mocks and fixtures for previews, tests and -mock launches
└── Resources/                 assets, Localizable.xcstrings, fonts
<App>Tests/                    mirrors the app: Domain/, Data/, Features/<Feature>/, TestSupport/
```

Where a new file goes, the naming rules and the "lite" variant for small apps are in `references/folder-structure.md`. The packaged version of the same layout (one local package, a target per layer and per feature) is in `references/modularization.md`.

## Dependency rules

| Layer | May import / reference | Must not |
|---|---|---|
| Domain | Foundation only | SwiftUI, UIKit, Data, Features, URLSession, persistence |
| Data | Domain, Foundation, persistence and network frameworks | SwiftUI, UIKit, Features |
| Features | Domain, Core, DesignSystem, PreviewSupport (DEBUG) | Data implementations, other features, `App/` types |
| Core, DesignSystem | Foundation, SwiftUI | Domain rules, Data, Features |
| App | everything (it is the composition root) | business logic |

Features talk to each other only through their parent coordinator. A feature never constructs a `Live…` type; it receives protocols in its `Dependencies`.

## Defaults

- **Swift 6 language mode, iOS 26+, Xcode 26+.** UI types (`View`s, view models, coordinators, routers, interactors, presenters, stores) are `@MainActor`. Domain and Data types are `nonisolated` and `Sendable`, and slow work (decoding, image processing) goes in `@concurrent` functions, so the default-`MainActor` setting can't trap it on the main thread.
- **State:** `@Observable` classes; `@State` owns them in views; `@Bindable` for bindings. No `ObservableObject` in new code.
- **Screen state** is one enum (`loading / loaded / empty / failed`), so impossible combinations can't exist and every screen has its empty and error states.
- **Navigation:** typed `Route` enums, one `Router<Route>` per `NavigationStack`, owned by that flow's coordinator. Views and view models never touch the router. They call closures the coordinator gave them.
- **DI:** initializer injection everywhere. `AppContainer` is the only place that picks implementations (`live()` / `mock()`). No singletons outside `App/`.
- **Errors:** Data maps transport errors to `DomainError` and lets cancellation through. View models and presenters turn `DomainError` into localized, user-facing text.
- **Async:** `.task { await viewModel.load() }`, which cancels itself when the view goes away. No `Task {}` in `init`, no work in `init`.
- **Naming:** `<Screen>View`, `<Screen>ViewModel`, `<Feature>Coordinator`, `<Feature>Route`, `<Thing>Repository` (protocol) / `Live<Thing>Repository` / `Mock<Thing>Repository`, `<Verb><Thing>UseCase`. One primary type per file, and the file is named after it.

## Rules

1. **Domain knows nothing about the outside world.** Entities are values and repositories are protocols. *Why:* the rules can be tested in milliseconds and survive a backend, database or UI rewrite.
2. **Views are a function of state.** They lay out what the view model or store exposes and forward user intents. No formatting, no networking, no `if user.isPro && items.count > 3` in a view. *Why:* the logic becomes testable and the view stays cheap to re-render.
3. **One screen, one state owner.** Each screen has one view model (or one VIP store), owned with `@State`. Child views get plain values and closures, not the view model. *Why:* data flows one way, previews are trivial, and SwiftUI re-renders only what changed.
4. **Coordinators decide what comes next; screens only say what happened.** A view model calls `onSelect(id)`. It never pushes a route. *Why:* flows can be reordered, reused in another tab, or deep-linked without touching screens.
5. **Depend on protocols only at real boundaries.** Repositories, transports, clocks and anything with a live and a mock version get a protocol. Your own view models and value types don't. *Why:* protocols for everything doubles the files and hides the code without adding a seam you use.
6. **Construct dependencies in one place.** `AppContainer` builds live implementations. Coordinators receive a feature's `Dependencies` and pass each screen only what it uses. *Why:* swapping a mock or a backend is a one-line change, and hidden singletons can't leak state between tests.
7. **No cross-feature imports.** If two features need the same thing, it moves down into Domain, Core or DesignSystem. *Why:* features stay deletable and, later, extractable into packages without untangling.
8. **Grow by splitting, not by stacking.** A view over ~200 lines gets subviews. A view model over ~300 lines or with more than ~5 dependencies gets a use case extracted or the screen split. Any file over ~400 lines needs a reason. *Why:* "massive" anything is where bugs and merge conflicts live.
9. **Respect the project's existing conventions.** In an existing app, match its pattern and naming even where this skill would choose differently, and record proposed changes in `ARCHITECTURE.md` instead of mixing two styles in one feature. *Why:* consistency is worth more than any single pattern.
10. **Accessibility and localization belong to the presentation layer.** View models and presenters produce localized strings (`String(localized:)`), including accessibility labels and values. DesignSystem components support Dynamic Type and carry their traits by default. *Why:* it's then tested with the logic and can't be forgotten view by view. If the project uses the `ios-localization` skill's typed `L10n` keys, use those instead of string literals.
11. **Keep the main actor free.** Decoding, sorting large collections, image work and persistence queries run in `@concurrent` functions or actors in Data. View models only `await` them. *Why:* with default `MainActor` isolation, anything not marked otherwise runs on the main thread and drops frames.
12. **Every screen previews with mocks.** Each screen has `#Preview`s for its loaded, empty and failed states, built from `PreviewSupport` mocks. *Why:* it proves the screen is decoupled, and it is the fastest feedback loop you have.

## Output

When you finish, tell the user:
- The pattern and layout used (and why, if you chose).
- The files created or moved, grouped by layer.
- Manual wire-up still needed (Xcode target membership for non-synchronised folders, `@main`, Info.plist URL scheme for deep links).
- The audit result (errors or warnings left, with reasons), and the tests added and their result.
- Any decisions worth recording, with a line added to the decision log in `ARCHITECTURE.md`.

## Files

| Need | Read |
|---|---|
| Principles: SOLID for Swift, the dependency rule, concurrency by layer, anti-patterns | `references/principles.md` |
| Where every kind of file goes, naming, lite variant | `references/folder-structure.md` |
| MVVM-C screens, view model shape, outputs, coordinator factory | `references/mvvm-c.md` |
| Clean Swift (VIP) on SwiftUI: the cycle, ownership, data passing | `references/clean-swift-vip.md` |
| Routes, flows, tabs, sheets, deep links, state restoration | `references/navigation.md` |
| Composition root, feature dependencies, mocks, environment | `references/dependency-injection.md` |
| When and how to split into local Swift packages | `references/modularization.md` |
| Auditing and migrating an existing codebase step by step | `references/existing-projects.md` |
| What to test in each layer, with Swift Testing examples | `references/testing.md` |
| Review checklist before calling the architecture done | `references/quality-checklist.md` |
| Copy-ready code (scaffold uses these) | `templates/foundation/`, `templates/mvvmc/`, `templates/vip/`, `templates/modular/Package.swift`, `templates/ARCHITECTURE.md` |
| Logic in a macOS-buildable core package, driven by a CLI and behaviour tests without the simulator (manual-only: only when the user asks for it) | skill `ios-headless-cli` |
