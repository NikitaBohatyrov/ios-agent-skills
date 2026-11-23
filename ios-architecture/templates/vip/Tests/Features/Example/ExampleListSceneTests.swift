import Foundation
import Testing
@testable import AppModule

/// Interactor tests: real use case, mock repository, a spy in place of the presenter.
@MainActor
struct ExampleListInteractorTests {
    @Test func loadHandsItemsToThePresenterNewestFirst() async {
        let presenter = PresenterSpy()
        let interactor = ExampleListInteractor(
            presenter: presenter,
            fetchItems: FetchItemsUseCase(repository: MockItemRepository())
        )

        await interactor.load(request: .init())

        guard case .success(let items)? = presenter.responses.last?.result else {
            Issue.record("Expected a successful response")
            return
        }
        #expect(items.map(\.title) == ["Second item", "First item", "Third item"])
        #expect(interactor.items == items)
    }

    @Test func failureHandsTheDomainErrorToThePresenter() async {
        let presenter = PresenterSpy()
        let interactor = ExampleListInteractor(
            presenter: presenter,
            fetchItems: FetchItemsUseCase(repository: MockItemRepository(result: .failure(.offline)))
        )

        await interactor.load(request: .init())

        guard case .failure(let error)? = presenter.responses.last?.result else {
            Issue.record("Expected a failed response")
            return
        }
        #expect(error == .offline)
    }
}

/// Presenter tests: feed a response, inspect what reaches the display.
@MainActor
struct ExampleListPresenterTests {
    @Test func emptyResultBecomesTheEmptyState() {
        let display = DisplaySpy()
        let presenter = ExampleListPresenter()
        presenter.display = display

        presenter.presentLoad(response: .init(result: .success([])))

        guard case .empty? = display.viewModels.last?.content else {
            Issue.record("Expected the empty state")
            return
        }
    }

    @Test func itemsBecomeRowsInTheSameOrder() {
        let display = DisplaySpy()
        let presenter = ExampleListPresenter()
        presenter.display = display

        presenter.presentLoad(response: .init(result: .success(Item.samples)))

        guard case .rows(let rows)? = display.viewModels.last?.content else {
            Issue.record("Expected rows")
            return
        }
        #expect(rows.map(\.id) == Item.samples.map(\.id))
    }

    @Test func offlineFailureBecomesAMessage() {
        let display = DisplaySpy()
        let presenter = ExampleListPresenter()
        presenter.display = display

        presenter.presentLoad(response: .init(result: .failure(.offline)))

        guard case .failed(let message)? = display.viewModels.last?.content else {
            Issue.record("Expected a failure message")
            return
        }
        #expect(!message.isEmpty)
    }
}

@MainActor
private final class PresenterSpy: ExampleListPresentationLogic {
    private(set) var responses: [ExampleList.Load.Response] = []

    func presentLoad(response: ExampleList.Load.Response) {
        responses.append(response)
    }
}

@MainActor
private final class DisplaySpy: ExampleListDisplayLogic {
    private(set) var viewModels: [ExampleList.Load.ViewModel] = []

    func displayLoad(viewModel: ExampleList.Load.ViewModel) {
        viewModels.append(viewModel)
    }
}
