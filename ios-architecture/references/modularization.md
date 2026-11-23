# Modularization with local Swift packages

The same layout, enforced by the compiler: one local package with a target per layer and per feature. Template: `templates/modular/Package.swift`.

## When

Stay in a single target (folders only) until one of these hurts:
- Incremental builds or SwiftUI previews get slow because every change rebuilds everything.
- Two or more developers keep conflicting in the same areas, or you want ownership per feature.
- An app extension (widget, App Intents, watch app) needs Domain/Data code.
- Layer violations keep sneaking in despite reviews and `audit.py`.

Modularizing a small app early costs `public` boilerplate and slower iteration for no gain. A module with fewer than ~5 files is usually a folder in disguise.

## Shape

```
MyApp/
├── MyApp.xcodeproj
├── MyApp/                         thin app target
│   ├── App/                       @main, AppContainer, AppCoordinator, RootView, DeepLink
│   └── Resources/
└── Packages/Modules/
    ├── Package.swift
    ├── Sources/
    │   ├── Domain/                Entities/ Repositories/ UseCases/ DomainError.swift
    │   ├── DataLayer/             Network/ DTOs/ Persistence/ Repositories/
    │   ├── Core/                  Navigation/Router.swift, Extensions/
    │   ├── DesignSystem/          Tokens/ Components/ (+ Resources/ for colors, fonts)
    │   ├── PreviewSupport/        mocks + samples (#if DEBUG)
    │   ├── NotesFeature/          NotesCoordinator, NotesRoute, NotesFlowView, screens
    │   └── SettingsFeature/
    └── Tests/
        ├── DomainTests/  DataLayerTests/  NotesFeatureTests/
```

One package with many targets is simpler than one package per module: a single manifest, one place to read the graph, and Xcode handles it well. Split into separate packages only when a module is shared with another app or repo.

## Dependency graph

```
App ──► NotesFeature, SettingsFeature, DataLayer, Domain, Core, DesignSystem
NotesFeature ──► Domain, Core, DesignSystem, PreviewSupport
DataLayer ──► Domain
PreviewSupport ──► Domain
Domain ──► (nothing)
```

Features never depend on DataLayer or on each other. That rule is now a compile error, not a review comment.

The Data layer's module is called `DataLayer`, not `Data`: a module named `Data` collides with `Foundation.Data` as soon as anything is module-qualified. Inside it, keep the same folders (`Network/`, `DTOs/`, `Persistence/`, `Repositories/`).

## Concurrency settings per target

- UI targets (features, Core, DesignSystem): `.defaultIsolation(MainActor.self)` plus `NonisolatedNonsendingByDefault` and `InferIsolatedConformances`, matching a new Xcode 26 app target.
- Logic targets (Domain, DataLayer, PreviewSupport): default `nonisolated`, plus `NonisolatedNonsendingByDefault`. Slow work is `@concurrent`.

The template's manifest sets both. Keep the explicit `@MainActor` / `nonisolated` annotations from the templates anyway: the code then means the same thing in every target.

## Access control

Inside a package target, only `public` declarations are visible to other targets.
- Domain: entities, repository protocols, use cases, `DomainError` are `public`, with `public init`s (memberwise inits are internal).
- DataLayer: repositories and the API client are `public` (the app builds them); DTOs and mapping stay `internal`.
- Features: `public` coordinator, its `Dependencies` (with a `public init`), the flow view and the route. Screens and view models stay `internal`.
- Tests use `@testable import NotesFeature` to reach internals.

## Extraction recipe (from the single-target layout)

Do it one target at a time, keeping the app building after each step:

1. **Create the package**: File › New › Package (Library) inside `Packages/`, don't create a separate git repo, add it to the project. Replace its manifest with the template and delete what you don't use yet.
2. **Domain first**: move `Domain/` into `Sources/Domain/`, make its API `public`, add the `Domain` product to the app target, add `import Domain` where needed. Build, test.
3. **Data next**: move `Data/` into `Sources/DataLayer/`, `import Domain`, make repositories and the client `public`. The app's `AppContainer` imports `DataLayer`.
4. **Core, DesignSystem, PreviewSupport**: move them; DesignSystem assets move to the target's `Resources/` and are read with `Bundle.module`.
5. **One feature at a time**: move `Features/Notes/` to `Sources/NotesFeature/`. Fix every cross-feature reference the compiler now reports by moving shared code down or adding outputs. Make the coordinator, `Dependencies`, flow view and route `public`.
6. **Tests**: move tests into the package's `Tests/` targets, or keep them in the app's test target with `@testable import`.
7. Re-run `audit.py` on `Packages/Modules` and on the app folder.

Move files with `git mv` and do moves and edits in separate commits, so history and reviews stay readable.

## Pitfalls

| Pitfall | Avoid it by |
|---|---|
| Circular dependencies | Shared types move down to Domain/Core; features never import features |
| A "Common" or "Shared" module everything depends on | Name modules by job; if it's business, it's Domain |
| Leaking Data types through public APIs (`public let dto`) | Map to entities; DTOs stay internal |
| `@_exported import` to save typing | Explicit imports show the graph |
| Too many tiny modules | Fewer than ~5 files: keep it a folder |
| Assets referenced with `Bundle.main` from a package | `Bundle.module`, generated asset symbols per target |
