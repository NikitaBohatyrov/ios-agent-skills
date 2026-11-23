import Observation

/// Every destination of the Items flow, pushed or presented. Routes carry identifiers, not models.
public enum ItemsRoute: Hashable, Identifiable, Sendable {
    case detail(Item.ID)

    public var id: Self { self }
}

/// What a route shows. The SwiftUI flow view switches over this to pick a view; the CLI
/// asks it for the focused node. Both get the same view model instance.
@MainActor
public enum ItemsScreen {
    case detail(ItemDetailViewModel)
}

/// Owns the Items flow: its navigation state, what comes after each screen, and the view
/// models for the routes on screen.
///
/// This is the Core half of an MVVM-C coordinator. The SwiftUI half (`ItemsFlowView` in the
/// app target) only maps `ItemsScreen` cases to views, so the CLI can walk the flow headlessly.
@MainActor
@Observable
public final class ItemsFlow {
    public let router = Router<ItemsRoute>()

    @ObservationIgnored
    public private(set) lazy var list = ItemsListViewModel(
        repository: repository,
        onSelect: { [weak self] id in self?.router.push(.detail(id)) }
    )

    @ObservationIgnored private var screens: [ItemsRoute: ItemsScreen] = [:]
    @ObservationIgnored private let repository: any ItemRepository

    public init(repository: any ItemRepository) {
        self.repository = repository
    }

    /// The screen for a route, created once and kept while the route is on screen.
    public func screen(for route: ItemsRoute) -> ItemsScreen {
        screens = screens.filter { router.visible.contains($0.key) }
        if let screen = screens[route] { return screen }
        let screen: ItemsScreen = switch route {
        case .detail(let id): .detail(ItemDetailViewModel(itemID: id, repository: repository))
        }
        screens[route] = screen
        return screen
    }

    /// Deep link entry: the list with the item's detail pushed on top.
    public func showItem(id: Item.ID) {
        router.reset(to: [.detail(id)])
    }
}
