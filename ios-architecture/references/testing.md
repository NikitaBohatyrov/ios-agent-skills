# Testing by layer

Swift Testing (`import Testing`) for unit tests; XCTest only for UI tests. For style and advanced features, the `swift-testing-pro` skill applies. Templates: `templates/mvvmc/Tests/`, `templates/vip/Tests/`.

## What to test where

| Layer | Test | With | Assert |
|---|---|---|---|
| Domain use cases | Every rule: ordering, filtering, validation, combining sources | Mock repositories | Returned values, thrown `DomainError` |
| Domain entities | Computed properties and validation | Plain values | Values |
| Data repositories | Mapping DTO → entity, error mapping, request building | A stub `HTTPTransport` returning canned `Data` + status | Entities, `DomainError`, the `URLRequest` sent |
| Data API client | Status handling, decoding strategy | Stub transport | Errors, decoded values |
| MVVM-C view models | State after each intent, outputs called | Real use cases over mock repositories, closures that record | `state`, recorded outputs |
| VIP interactors | Business flow, business state | Presenter spy, mock repositories | Responses sent to the spy, data store |
| VIP presenters | Formatting, localized messages, empty/error mapping | Display spy | View models sent to the spy |
| Coordinators | Flow: which output leads where, deep-link entry points | Mock dependencies | `router.path`, `router.sheet`, `router.cover` |
| `DeepLink` | URL parsing | URLs | Parsed case or `nil` |
| UI tests | 2–3 critical journeys | App launched with `-mock YES` | Elements exist, navigation works |
| Previews | Each screen's loaded / empty / failed states | `PreviewSupport` mocks | Visual check (and screenshot tooling) |

Views themselves get previews, not unit tests. If a view needs a unit test, logic leaked into it.

## Shapes

**View model**

```swift
@MainActor
struct NotesListViewModelTests {
    @Test func loadShowsRowsNewestFirst() async {
        let viewModel = NotesListViewModel(
            fetchNotes: FetchNotesUseCase(repository: MockNoteRepository()),
            onSelect: { _ in }
        )
        await viewModel.load()
        guard case .loaded(let rows) = viewModel.state else {
            Issue.record("Expected rows, got \(viewModel.state)"); return
        }
        #expect(rows.first?.title == "Second note")
    }

    @Test(arguments: [DomainError.offline, .unauthorized, .unexpected])
    func failureShowsAMessage(error: DomainError) async { … }
}
```

**Repository with a stub transport** (`<App>Tests/TestSupport/StubTransport.swift`)

```swift
nonisolated struct StubTransport: HTTPTransport {
    var status = 200
    var body = Data()
    func data(for request: URLRequest) async throws -> (Data, URLResponse) {
        let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil, headerFields: nil)!
        return (body, response)
    }
}

@Test func notFoundMapsToDomainError() async {
    let client = APIClient(baseURL: URL(string: "https://test.invalid")!, transport: StubTransport(status: 404))
    let repository = LiveNoteRepository(client: client)
    await #expect(throws: DomainError.notFound) { try await repository.note(id: UUID()) }
}
```

**VIP**: spies record what crosses each boundary (see `templates/vip/Tests/Features/Example/ExampleListSceneTests.swift`). One spy per protocol, `@MainActor`, `private(set) var` arrays of received values.

**Coordinator**

```swift
@MainActor
@Test func selectingANotePushesItsDetail() {
    let coordinator = NotesCoordinator(dependencies: .mock)
    coordinator.showNote(id: Note.samples[0].id)
    #expect(coordinator.router.path == [.detail(Note.samples[0].id)])
}
```

## Rules

1. **Test behaviour through the public surface** (intents, state, outputs). Don't make things `internal` just to poke at them; `@testable import` covers internals you truly need.
2. **Mocks return fixed data** (`samples` with stable IDs and dates). No randomness, no `Date()` inside assertions; inject a clock if time matters.
3. **No sleeping.** Await the async intent. If you need to test latency or cancellation, give the mock a latency and cancel the task.
4. **One reason to fail per test.** Parameterize (`@Test(arguments:)`) instead of looping.
5. **Main-actor suites** (`@MainActor struct …Tests`) for anything that touches view models, coordinators or VIP parts.
6. **Every bug fix adds a test** at the lowest layer that could have caught it.
7. **Fast by default.** Unit tests run without network, disk or simulator UI. Keep the suite under a few seconds so it runs on every change.
