import Foundation

/// What the view can ask the list scene to do.
@MainActor
protocol ExampleListBusinessLogic: AnyObject, Sendable {
    func load(request: ExampleList.Load.Request) async
}

/// Business state the scene keeps. With value-based SwiftUI navigation, other scenes receive
/// identifiers through routes instead of reading this store, so keep it small.
@MainActor
protocol ExampleListDataStore: AnyObject {
    var items: [Item] { get }
}

/// Runs the scene's business logic. It calls use cases (the Clean Swift "worker" role), keeps
/// business state and hands raw results to the presenter. No formatting, no SwiftUI.
@MainActor
final class ExampleListInteractor: ExampleListBusinessLogic, ExampleListDataStore {
    private(set) var items: [Item] = []

    private let presenter: any ExampleListPresentationLogic
    private let fetchItems: FetchItemsUseCase

    init(presenter: any ExampleListPresentationLogic, fetchItems: FetchItemsUseCase) {
        self.presenter = presenter
        self.fetchItems = fetchItems
    }

    func load(request: ExampleList.Load.Request) async {
        do {
            items = try await fetchItems()
            presenter.presentLoad(response: .init(result: .success(items)))
        } catch is CancellationError {
            // The view went away mid-load; there is nothing to present.
        } catch {
            presenter.presentLoad(response: .init(result: .failure(error as? DomainError ?? .unexpected)))
        }
    }
}
