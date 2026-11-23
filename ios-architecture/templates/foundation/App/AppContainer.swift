import Foundation

/// The composition root: the only place that decides which implementation backs each protocol.
///
/// Build it once in the `App` and hand it to `AppCoordinator`. Each feature declares the
/// dependencies it needs (`<Feature>Coordinator.Dependencies`), and this container builds them.
/// Nothing outside `App/` creates `Live…` types or touches `.shared` singletons.
@MainActor
final class AppContainer {
    let itemRepository: any ItemRepository

    init(itemRepository: any ItemRepository) {
        self.itemRepository = itemRepository
    }

    static func live() -> AppContainer {
        // Point this at your server, or read it from Info.plist / an xcconfig per build configuration.
        let baseURL = URL(string: "https://api.myapp.dev")!
        let client = APIClient(baseURL: baseURL, transport: URLSessionTransport(session: .shared))
        return AppContainer(itemRepository: LiveItemRepository(client: client))
    }

    #if DEBUG
    /// In-memory data for previews, UI tests and `-mock YES` launches.
    static func mock() -> AppContainer {
        AppContainer(itemRepository: MockItemRepository())
    }
    #endif

    // MARK: Feature dependencies, one per feature

    var example: ExampleCoordinator.Dependencies {
        ExampleCoordinator.Dependencies(
            fetchItems: FetchItemsUseCase(repository: itemRepository),
            itemRepository: itemRepository
        )
    }
}
