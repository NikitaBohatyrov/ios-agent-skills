import SwiftUI

/// Owns the Example flow: its navigation state, what comes after each screen, and how
/// each screen is built.
///
/// Screens report what happened through closures (`onSelect`, `onShowAbout`). They never
/// see the router, other screens or other features. Anything that leaves this flow goes
/// out through an output (`onOpenSettings`) to the parent coordinator.
@MainActor
final class ExampleCoordinator {
    /// Exactly what this feature needs from the rest of the app. `AppContainer` builds it.
    struct Dependencies {
        let fetchItems: FetchItemsUseCase
        let itemRepository: any ItemRepository
    }

    let router = Router<ExampleRoute>()

    /// Output to the parent coordinator.
    var onOpenSettings: (() -> Void)?

    private let dependencies: Dependencies

    /// The root screen's view model lives as long as the flow, so it survives pushes and pops.
    private lazy var listViewModel = ExampleListViewModel(
        fetchItems: dependencies.fetchItems,
        onSelect: { [weak self] id in
            self?.router.push(.detail(id))
        },
        onShowAbout: { [weak self] in
            self?.router.present(.about)
        }
    )

    init(dependencies: Dependencies) {
        self.dependencies = dependencies
    }

    // MARK: Flow

    /// Entry point for deep links: the list, with the item's detail pushed on top.
    func showItem(id: Item.ID) {
        router.reset(to: [.detail(id)])
    }

    // MARK: Factory

    func makeRoot() -> some View {
        ExampleListView(viewModel: listViewModel)
    }

    @ViewBuilder
    func view(for route: ExampleRoute) -> some View {
        switch route {
        case .detail(let id):
            ExampleDetailView(viewModel: ExampleDetailViewModel(
                itemID: id,
                repository: dependencies.itemRepository
            ))
        case .about:
            ExampleAboutView(
                onOpenSettings: { [weak self] in
                    self?.router.dismiss()
                    self?.onOpenSettings?()
                },
                onDone: { [weak self] in
                    self?.router.dismiss()
                }
            )
        }
    }
}

#if DEBUG
extension ExampleCoordinator.Dependencies {
    /// Mock dependencies for previews and tests.
    static var mock: Self {
        Self(
            fetchItems: FetchItemsUseCase(repository: MockItemRepository()),
            itemRepository: MockItemRepository()
        )
    }
}
#endif
