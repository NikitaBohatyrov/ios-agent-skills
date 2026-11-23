# MVVM-C on SwiftUI

**Model** (Domain) · **View** (layout) · **ViewModel** (state + presentation logic for one screen) · **Coordinator** (flow: what comes next and how screens are built).

Templates: `templates/mvvmc/Features/Example/` (coordinator, route, flow view, list, detail, about) and `templates/mvvmc/Tests/`.

## Who does what

| Type | Owns | Knows | Never |
|---|---|---|---|
| `<Screen>View` | Layout, bindings, `.task` to start loading | Its view model | Formats data, calls repositories, pushes routes |
| `<Screen>ViewModel` | One `state` enum, intent methods | Use cases / repository protocols, output closures | Imports SwiftUI, sees the router or other screens |
| `<Feature>Coordinator` | `Router<Route>`, root view model, flow decisions | `Dependencies`, routes, screens of this feature | Business rules, other features' internals |
| `<Feature>FlowView` | Nothing (binds the router to `NavigationStack`, sheets, covers) | Coordinator | Logic |
| `<Feature>Route` | The list of destinations | Entity IDs | Models, closures, view types |

## View model shape

```swift
@MainActor
@Observable
final class NotesListViewModel {
    enum State: Equatable {
        case idle, loading, loaded([Row]), empty, failed(message: String)
    }
    struct Row: Identifiable, Equatable { let id: Note.ID; let title: String; let subtitle: String }

    private(set) var state: State = .idle

    private let fetchNotes: FetchNotesUseCase      // dependencies: protocols or use cases
    private let onSelect: (Note.ID) -> Void        // outputs: what happened, not where to go

    init(fetchNotes: FetchNotesUseCase, onSelect: @escaping (Note.ID) -> Void) { … }

    func load() async { … }                        // intents: verbs the view calls
    func select(_ id: Note.ID) { onSelect(id) }
}
```

Rules:
1. **`@MainActor @Observable final class`**, no `ObservableObject`. Import `Foundation` and `Observation`, not SwiftUI. If you need a `Color` or `Image`, expose a semantic value (`.warning`, a symbol name) and map it in the view.
2. **One state enum** covering loading, content, empty and failure. Extra independent properties are fine for genuinely independent state (a search query, a selected filter).
3. **Display-ready values.** Rows carry formatted strings; messages are localized (`String(localized:)`). Views never call `.formatted` on domain values.
4. **Dependencies in `init`**, as use cases or repository protocols. Never `AppContainer`, never `.shared`.
5. **Outputs as closures** (`onSelect`, `onFinish`, `onOpenSettings`). Name them for what happened. The coordinator decides what it means.
6. **Async intents return when done** (`func load() async`), so tests can `await` them and the view can call them from `.task` and `.refreshable`.
7. **Cancellation is not failure.** `catch is CancellationError` leaves the state as it was (or back to `.idle`).
8. **Size limits.** Around 300 lines or 5 dependencies, extract a use case or split the screen.

## View shape

```swift
struct NotesListView: View {
    @State private var viewModel: NotesListViewModel
    init(viewModel: NotesListViewModel) { _viewModel = State(initialValue: viewModel) }

    var body: some View {
        content
            .navigationTitle("Notes")
            .task { await viewModel.load() }
    }
    @ViewBuilder private var content: some View {
        switch viewModel.state { … }   // every case is a real view: spinner, list, empty, error + retry
    }
}
```

- The view owns its view model with `@State`. The coordinator creates it; `@State` keeps the first instance even if SwiftUI re-runs the destination builder, so view-model creation must be cheap (no work in `init`).
- The root screen's view model lives on the coordinator (`private lazy var listViewModel`) so it survives pops and tab switches.
- Child views take plain values and closures: `NoteRowView(title:subtitle:)`, not the view model. Use `@Bindable var viewModel` in a child only when it edits several of the parent's properties.
- Every screen ships `#Preview`s for loaded, empty and failed states built from `PreviewSupport` mocks.

## Coordinator shape

```swift
@MainActor
final class NotesCoordinator {
    struct Dependencies { let fetchNotes: FetchNotesUseCase; let noteRepository: any NoteRepository }

    let router = Router<NotesRoute>()
    var onOpenSettings: (() -> Void)?               // outputs to the parent coordinator

    private let dependencies: Dependencies
    private lazy var listViewModel = NotesListViewModel(
        fetchNotes: dependencies.fetchNotes,
        onSelect: { [weak self] id in self?.router.push(.detail(id)) }
    )

    init(dependencies: Dependencies) { self.dependencies = dependencies }

    func makeRoot() -> some View { NotesListView(viewModel: listViewModel) }

    @ViewBuilder
    func view(for route: NotesRoute) -> some View {
        switch route {
        case .detail(let id):
            NoteDetailView(viewModel: NoteDetailViewModel(noteID: id, repository: dependencies.noteRepository))
        case .about:
            NotesAboutView(onDone: { [weak self] in self?.router.dismiss() })
        }
    }
}
```

- **Factory + flow in one place.** `view(for:)` is the only code that builds this feature's screens, so dependencies flow in one direction.
- **`[weak self]` in every output closure.** The coordinator owns the view models that hold these closures.
- **Plain class, not `@Observable`.** Observable state lives in the router; the coordinator itself doesn't change.
- **Outputs for anything outside the feature.** Opening another feature, finishing onboarding, signing out: a closure the parent sets.
- **One coordinator per flow, not per screen.** A single-screen feature shown inside another flow needs no coordinator; the parent's factory builds it.

## Flow view

`<Feature>FlowView` binds `router.path`, `router.sheet` and `router.cover` to `NavigationStack(path:)`, `.sheet(item:)` and `.fullScreenCover(item:)`, and sends every route to the same factory. Modals get their own `NavigationStack` so they can show titles and toolbar buttons. See `navigation.md` for nested flows inside a sheet and for deep links.

## Forms and editing

- Keep the draft in the view model (`var draft: NoteDraft`, a value type) and bind fields with `@Bindable var viewModel` or `$viewModel.draft.title` from `@State`.
- Validation is a Domain rule (`NoteDraft.validate() -> [ValidationIssue]` or a use case). The view model maps issues to messages.
- Saving: `func save() async`, which sets `.saving`, calls the use case, then calls `onSaved(note)` so the coordinator can dismiss.

## When the view model is overkill

Static screens, a screen showing values it was given, or a toggle bound to one stored setting: use a plain view with values in and closures out (see `ExampleAboutView`). Add a view model when the screen loads data, validates, formats or has more than one async operation.
