# {{APP_NAME}} architecture

Read this before adding or moving code. Agents: this file overrides generic defaults. When a decision changes, update this file in the same commit.

- **Screen pattern:** {{PATTERN}}
- **Layers:** Clean Architecture: Domain, Data, Features, plus the composition root in `App/`
- **Baseline:** SwiftUI, iOS {{DEPLOYMENT_TARGET}}+, Swift 6 language mode, `@Observable` state, Swift Testing
- **Created:** {{DATE}} with the `ios-architecture` skill

## Folders

| Folder | Holds | Never holds |
|---|---|---|
| `App/` | `@main`, `AppContainer` (builds live/mock dependencies), `AppCoordinator` (flows, tabs, cross-feature navigation), `RootView`, `DeepLink` | Business logic, screens |
| `Core/` | Feature-agnostic plumbing: `Navigation/Router`, extensions, logging, utilities | Business rules, feature types |
| `Domain/` | `Entities/` (values), `Repositories/` (protocols), `UseCases/`, `DomainError` | SwiftUI, UIKit, URLSession, persistence, DTOs |
| `Data/` | `Network/` (APIClient, transport, error mapping), `DTOs/`, `Persistence/`, `Repositories/` (`Live…`) | SwiftUI, UIKit, feature types |
| `Features/<Feature>/` | `<Feature>Coordinator` (+ `Dependencies`), `<Feature>Route`, `<Feature>FlowView`, one folder per screen | `Live…` types, other features' types |
| `DesignSystem/` | Colors, typography, spacing, reusable components | Feature logic |
| `PreviewSupport/` | `#if DEBUG` mock repositories and sample data for previews, tests and `-mock YES` | Production code |
| `Resources/` | Assets, `Localizable.xcstrings`, fonts | Code |
| `{{APP_NAME}}Tests/` | Mirrors the app: `Domain/`, `Data/`, `Features/<Feature>/`, `TestSupport/` | |

## Dependency rules

- Domain imports Foundation only. Data imports Domain. Features import Domain, Core, DesignSystem and (in DEBUG) PreviewSupport. Only `App/` sees everything.
- Features never reference another feature. Cross-feature navigation goes out through a coordinator output (`onOpenSettings`) and the parent coordinator decides.
- Implementations are chosen only in `AppContainer` (`live()` / `mock()`). No singletons (`.shared`) outside `App/`.

## Screens

{{PATTERN_RULES}}

## Navigation

- Each `NavigationStack` has one `Router<Route>` owned by its feature coordinator. Routes are `Hashable` enums carrying identifiers, never models.
- The coordinator's `view(for:)` builds every destination, pushed or modal. Screens report intents through closures; they never push, present or dismiss.
- Deep links are parsed once into `DeepLink` and handled by `AppCoordinator.handle(_:)`.

## Concurrency

- UI types (views, view models, coordinators, routers{{VIP_UI_TYPES}}) are `@MainActor`.
- Domain and Data types are `nonisolated` and `Sendable`. Slow work (decoding, heavy mapping, persistence queries) runs in `@concurrent` functions or actors in Data.
- Async work starts from `.task` in views (auto-cancelled). No `Task {}` in initializers.

## Testing

- Use cases and repositories: Swift Testing with mock repositories / transports.
- {{TEST_RULE}}
- Coordinators: drive outputs, assert `router.path`, `router.sheet`.
- Every screen has `#Preview`s for loaded, empty and failed states using `PreviewSupport` mocks.

## Adding things

```bash
# a feature (coordinator + route + flow + two screens + tests), with its Domain/Data files
python3 {{SKILLS_PATH}}/ios-architecture/scripts/scaffold.py feature <Name> --entity <Entity> --pattern {{PATTERN_KEY}} --src {{SRC_DIR}} --tests {{TESTS_DIR}} --module {{APP_MODULE}} --with-domain
# one more screen inside a feature
python3 {{SKILLS_PATH}}/ios-architecture/scripts/scaffold.py screen <ScreenName> --feature <Feature> --entity <Entity> --pattern {{PATTERN_KEY}} --src {{SRC_DIR}}
# check the boundaries
python3 {{SKILLS_PATH}}/ios-architecture/scripts/audit.py {{SRC_DIR}}
```

## Decision log

Add a line whenever you choose something a newcomer would otherwise question.

| Date | Decision | Why |
|---|---|---|
| {{DATE}} | {{PATTERN}} screens on Clean Architecture layers | Default of the `ios-architecture` skill |
