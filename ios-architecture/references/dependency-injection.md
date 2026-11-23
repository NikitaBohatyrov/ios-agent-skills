# Dependency injection

Initializer injection, one composition root, no framework. Templates: `templates/foundation/App/AppContainer.swift`, each coordinator's `Dependencies`, `templates/foundation/PreviewSupport/`.

## The chain

```
@main App
  └─ AppContainer.live() / .mock()        picks implementations (the only place that does)
       └─ AppCoordinator(container:)
            └─ NotesCoordinator(dependencies: container.notes)      a small struct per feature
                 └─ NotesListViewModel(fetchNotes:, onSelect:)       only what the screen uses
```

- **AppContainer** holds long-lived implementations (repositories, API client, stores) and builds each feature's `Dependencies` in a computed property.
- **`<Feature>Coordinator.Dependencies`** is the feature's whole contract with the app: use cases and repository protocols, nothing concrete. In a modular app it is the feature target's public input.
- **Screens** get only the dependencies they use, through `init`.

## AppContainer

```swift
@MainActor
final class AppContainer {
    let noteRepository: any NoteRepository
    let tagRepository: any TagRepository

    static func live() -> AppContainer {
        let client = APIClient(baseURL: Config.apiBaseURL, transport: URLSessionTransport(session: .shared))
        let notes = LiveNoteRepository(client: client)
        return AppContainer(noteRepository: notes, tagRepository: LiveTagRepository(client: client))
    }

    #if DEBUG
    static func mock() -> AppContainer {
        AppContainer(noteRepository: MockNoteRepository(), tagRepository: MockTagRepository())
    }
    #endif

    var notes: NotesCoordinator.Dependencies {
        .init(fetchNotes: FetchNotesUseCase(repository: noteRepository), noteRepository: noteRepository)
    }
}
```

- Create stateful things once (API client, caches, database). Create use cases on demand; they're cheap values.
- Configuration (base URLs, keys, feature flags) comes from build settings or Info.plist read here, never scattered.
- `.shared` singletons (`URLSession.shared`, `UserDefaults.standard`) appear only here, wrapped in or passed as a protocol.

## Choosing the container at launch

```swift
@main
struct MyAppApp: App {
    @State private var coordinator: AppCoordinator

    init() {
        #if DEBUG
        let useMocks = ProcessInfo.processInfo.arguments.contains("-mock")
        let container: AppContainer = useMocks ? .mock() : .live()
        #else
        let container = AppContainer.live()
        #endif
        let onboarded = UserDefaults.standard.bool(forKey: AppCoordinator.onboardingKey)
        _coordinator = State(initialValue: AppCoordinator(container: container, hasCompletedOnboarding: onboarded))
    }

    var body: some Scene { WindowGroup { RootView(coordinator: coordinator) } }
}
```

UI tests and screenshot runs launch with `-mock YES` and get deterministic data with no network.

## Mocks

- Live in `PreviewSupport/` inside `#if DEBUG`, `nonisolated` and `Sendable`, conforming to the Domain protocol.
- Configurable per use: `MockNoteRepository(result: .failure(.offline), latency: .seconds(1))`.
- Sample data (`Note.samples`) has fixed IDs and dates so tests can assert on it.
- Test-only doubles that record calls (spies) go in `<App>Tests/TestSupport/`, not in the app.

## SwiftUI environment: when to use it

Use `@Environment` for **values that UI subtrees read**, not for services:
- Good: design tokens, a theme, the current user's display preferences, an `openURL`-style action, `@Entry var analyticsScreenName`.
- Avoid: repositories and use cases through the environment. They become invisible dependencies, a missing value only shows up at runtime, and previews need the whole environment.

If a deep subtree needs one service (an image loader used by many rows), pass a small protocol through a custom `@Entry` with a safe default, and document it in `ARCHITECTURE.md`.

## Third-party DI libraries

Not needed for this layout. Swinject, Factory, Needle and swift-dependencies all work, but they add a framework your reviewers must learn. Reach for one only when the container's computed properties grow past what one file can hold, and even then prefer splitting `AppContainer` into extensions per area (`AppContainer+Notes.swift`).

## Checks

- `grep -rn "\.shared\b" <App>/Features <App>/Domain <App>/Data` returns nothing, or only lines with a recorded reason.
- No `Live` type name appears outside `App/` and `Data/` (`audit.py` checks this).
- Every screen's `#Preview` builds with mocks only.
