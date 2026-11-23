# Folder structure

One layout for every app. A feature can be deleted by deleting its folder; a newcomer can guess any file's location from its name.

## Full tree (single app target)

```
MyApp/                                   repo root (ARCHITECTURE.md lives here)
├── ARCHITECTURE.md
├── MyApp.xcodeproj
├── MyApp/                               app target, synchronised folder
│   ├── App/
│   │   ├── MyAppApp.swift               @main: owns AppCoordinator in @State
│   │   ├── AppContainer.swift           composition root: live() / mock(), feature Dependencies
│   │   ├── AppCoordinator.swift         flows, tabs, cross-feature outputs, deep-link handling
│   │   ├── RootView.swift               flow switch + TabView
│   │   └── DeepLink.swift               URL → DeepLink enum
│   ├── Core/
│   │   ├── Navigation/Router.swift      generic Router<Route>
│   │   ├── Extensions/                  Date+Formatting.swift, Collection+Safe.swift
│   │   └── Logging/                     Logger categories
│   ├── Domain/
│   │   ├── Entities/                    Note.swift, Tag.swift
│   │   ├── Repositories/                NoteRepository.swift (protocols only)
│   │   ├── UseCases/                    FetchNotesUseCase.swift, ArchiveNoteUseCase.swift
│   │   └── DomainError.swift
│   ├── Data/
│   │   ├── Network/                     APIClient.swift, ErrorMapping.swift, Endpoints+Notes.swift
│   │   ├── DTOs/                        NoteDTO.swift
│   │   ├── Persistence/                 NoteStore.swift (SwiftData), KeychainStore.swift
│   │   └── Repositories/                LiveNoteRepository.swift
│   ├── Features/
│   │   ├── Notes/
│   │   │   ├── NotesCoordinator.swift   flow + factory + Dependencies
│   │   │   ├── NotesRoute.swift
│   │   │   ├── NotesFlowView.swift
│   │   │   ├── List/                    NotesListView.swift, NotesListViewModel.swift
│   │   │   │   └── Components/          NoteRowView.swift (feature-only subviews)
│   │   │   └── Detail/                  NoteDetailView.swift, NoteDetailViewModel.swift
│   │   └── Settings/
│   ├── DesignSystem/
│   │   ├── Tokens/                      Spacing.swift, Colors.swift, Typography.swift
│   │   └── Components/                  PrimaryButton.swift, Card.swift
│   ├── PreviewSupport/                  #if DEBUG
│   │   ├── MockNoteRepository.swift     + Note.samples
│   │   └── PreviewContainer.swift       optional helpers
│   └── Resources/
│       ├── Assets.xcassets
│       └── Localizable.xcstrings
├── MyAppTests/                          mirrors the app
│   ├── Domain/                          FetchNotesUseCaseTests.swift
│   ├── Data/                            LiveNoteRepositoryTests.swift (stub transport)
│   ├── Features/Notes/                  NotesListViewModelTests.swift, NotesCoordinatorTests.swift
│   └── TestSupport/                     StubTransport.swift, spies
└── MyAppUITests/                        a few smoke flows, launched with -mock YES
```

VIP features replace each screen folder's contents with the scene files:

```
Features/Notes/List/
├── NotesListView.swift          renders the store, sends requests
├── NotesListInteractor.swift    business logic (+ BusinessLogic, DataStore protocols)
├── NotesListPresenter.swift     formatting (+ PresentationLogic protocol)
├── NotesListStore.swift         @Observable display state (+ DisplayLogic protocol)
├── NotesListRouter.swift        navigation closures (+ RoutingLogic protocol)
├── NotesListModels.swift        Request / Response / ViewModel per use case
└── NotesListConfigurator.swift  wires the cycle into NotesListScene
```

## Where does it go?

| You're adding… | Put it in | Notes |
|---|---|---|
| A business concept (Note, Invoice) | `Domain/Entities/` | Value type, `nonisolated`, `Sendable`, no Codable keys from the API |
| "Where data comes from" | `Domain/Repositories/` (protocol) + `Data/Repositories/Live…` | Protocol methods throw `DomainError` |
| A business rule used by more than one screen, or more than a pass-through | `Domain/UseCases/<Verb><Noun>UseCase.swift` | One public `callAsFunction` or one named method |
| JSON shapes from the server | `Data/DTOs/` | `toDomain()` mapping lives with the DTO |
| An endpoint | `Data/Network/` (`Endpoint` values, often `Endpoints+<Area>.swift`) | |
| Local storage (SwiftData, Core Data, Keychain, UserDefaults) | `Data/Persistence/` | Behind a repository protocol; `@Model` types stay in Data |
| A screen | `Features/<Feature>/<Screen>/` | View + view model, or a VIP scene |
| A subview used by one feature | `Features/<Feature>/<Screen>/Components/` | Plain values in, closures out |
| A subview used by two or more features | `DesignSystem/Components/` | No feature or domain types in its API |
| Colors, fonts, spacing, radii, icons | `DesignSystem/Tokens/` and `Resources/` | Feature views never use raw hex or magic numbers |
| Navigation for a flow | `Features/<Feature>/<Feature>Coordinator.swift`, `<Feature>Route.swift` | |
| App-wide flow, tabs, deep links | `App/AppCoordinator.swift`, `App/DeepLink.swift` | |
| Choosing implementations, environment config | `App/AppContainer.swift` | The only place with `Live…` and `.shared` |
| Extensions on Foundation/SwiftUI types with no business meaning | `Core/Extensions/<Type>+<Purpose>.swift` | If it encodes a rule, it belongs in Domain |
| Logging, analytics protocol, feature flags protocol | `Core/` (protocol) + `Data/` (implementation) | |
| Mocks and sample data | `PreviewSupport/` inside `#if DEBUG` | Shared by previews, unit tests and `-mock YES` launches |
| Test doubles used only by tests (spies, stub transports) | `<App>Tests/TestSupport/` | |
| App extensions (widgets, intents) | Their own target folder; share Domain/Data through a package when it grows | See `modularization.md` |

## Naming

| Kind | Pattern | Example |
|---|---|---|
| Screen view | `<Screen>View` | `NoteDetailView` |
| View model | `<Screen>ViewModel` | `NoteDetailViewModel` |
| VIP scene parts | `<Scene>Interactor`, `<Scene>Presenter`, `<Scene>Store`, `<Scene>Router`, `<Scene>Models`, `<Scene>Configurator`, `<Scene>Scene` | `NotesListPresenter` |
| VIP protocols | `<Scene>BusinessLogic`, `<Scene>DataStore`, `<Scene>PresentationLogic`, `<Scene>DisplayLogic`, `<Scene>RoutingLogic` | |
| Coordinator, route, flow view | `<Feature>Coordinator`, `<Feature>Route`, `<Feature>FlowView` | `NotesCoordinator` |
| Repository | protocol `<Thing>Repository`, `Live<Thing>Repository`, `Mock<Thing>Repository` | `LiveNoteRepository` |
| Use case | `<Verb><Thing>UseCase` | `ArchiveNoteUseCase` |
| DTO | `<Thing>DTO` | `NoteDTO` |
| Extension file | `<Type>+<Purpose>.swift` | `Date+Relative.swift` |
| Test | `<Type>Tests` in the mirrored folder | `NotesListViewModelTests` |

- One primary type per file, and the file is named after it. Small private helpers (a row view, a formatter) may share the file.
- Feature folders use the product's vocabulary (`Checkout`, `Notes`), not technical words (`Screens`, `Module1`).
- No `Manager`, `Helper`, `Utils`, `Common` or `Misc`. Name the job.
- No type names that shadow Swift or SwiftUI: avoid `Task`, `Result`, `State`, `View`, `Data`, `Image`, `List` as entity names (`TodoTask`, `ImageAsset`).

## Lite variant (prototypes, demos, one-screen features)

Keep the same folders, and drop ceremony where it buys nothing:
- **No use case** when a view model would only forward to one repository call. Inject the repository directly, and add the use case the moment a rule appears.
- **No coordinator** for a single-screen feature presented by another flow. The parent coordinator's factory builds the screen and passes closures.
- **No view model** for screens without logic (About, static info, a toggle bound to one setting).
- **Keep:** Domain/Data separation, repository protocols with mocks, one state enum per screen, routes and a router for any flow with more than one screen. These are what make a small app look professional and testable.

## Synchronised folders vs groups

Xcode 16+ creates **synchronised folders** (`PBXFileSystemSynchronizedRootGroup`): files you add on disk join the target automatically, and moving folders on disk is safe. Older projects use **groups** listed in `project.pbxproj`. There, files written to disk are invisible to the build until added in Xcode (File › Add Files, or drag into the navigator). Check before scaffolding:

```bash
grep -c PBXFileSystemSynchronizedRootGroup MyApp.xcodeproj/project.pbxproj
```

Don't hand-edit `project.pbxproj` to add files unless you must. If you do, add a `PBXFileReference`, a `PBXBuildFile`, the group child and the target's build-phase entry, with unique 24-hex IDs.
