import Foundation

@MainActor
protocol ExampleListRoutingLogic: AnyObject, Sendable {
    func routeToDetail(id: Item.ID)
    func routeToAbout()
}

/// Translates the scene's navigation into the flow.
///
/// The coordinator supplies the closures, so the scene never knows which stack, sheet or tab
/// it lives in. Data passing happens through the route (an identifier), not through data stores.
@MainActor
final class ExampleListRouter: ExampleListRoutingLogic {
    private let showDetail: (Item.ID) -> Void
    private let showAbout: () -> Void

    init(showDetail: @escaping (Item.ID) -> Void, showAbout: @escaping () -> Void) {
        self.showDetail = showDetail
        self.showAbout = showAbout
    }

    func routeToDetail(id: Item.ID) {
        showDetail(id)
    }

    func routeToAbout() {
        showAbout()
    }
}
