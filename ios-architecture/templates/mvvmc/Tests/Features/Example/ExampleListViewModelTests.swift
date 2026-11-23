import Foundation
import Testing
@testable import AppModule

/// View model tests: real use case, mock repository, outputs recorded by closures.
@MainActor
struct ExampleListViewModelTests {
    @Test func loadShowsRowsNewestFirst() async {
        let viewModel = makeViewModel()

        await viewModel.load()

        guard case .loaded(let rows) = viewModel.state else {
            Issue.record("Expected rows, got \(viewModel.state)")
            return
        }
        #expect(rows.map(\.title) == ["Second item", "First item", "Third item"])
    }

    @Test func emptyRepositoryShowsEmptyState() async {
        let viewModel = makeViewModel(result: .success([]))

        await viewModel.load()

        #expect(viewModel.state == .empty)
    }

    @Test(arguments: [DomainError.offline, .unauthorized, .unexpected])
    func failureShowsAMessage(error: DomainError) async {
        let viewModel = makeViewModel(result: .failure(error))

        await viewModel.load()

        guard case .failed(let message) = viewModel.state else {
            Issue.record("Expected failure, got \(viewModel.state)")
            return
        }
        #expect(!message.isEmpty)
    }

    @Test func selectingARowReportsItsID() {
        var selected: [Item.ID] = []
        let viewModel = makeViewModel(onSelect: { selected.append($0) })
        let id = Item.samples[0].id

        viewModel.select(id)

        #expect(selected == [id])
    }

    private func makeViewModel(
        result: Result<[Item], DomainError> = .success(Item.samples),
        onSelect: @escaping (Item.ID) -> Void = { _ in }
    ) -> ExampleListViewModel {
        ExampleListViewModel(
            fetchItems: FetchItemsUseCase(repository: MockItemRepository(result: result)),
            onSelect: onSelect,
            onShowAbout: {}
        )
    }
}

/// Coordinator tests check the flow: which route follows which output.
@MainActor
struct ExampleCoordinatorTests {
    @Test func deepLinkResetsTheStackToTheDetail() {
        let coordinator = ExampleCoordinator(dependencies: .mock)
        coordinator.router.push(.about)
        let id = Item.samples[1].id

        coordinator.showItem(id: id)

        #expect(coordinator.router.path == [.detail(id)])
        #expect(coordinator.router.sheet == nil)
    }
}
