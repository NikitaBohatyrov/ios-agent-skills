import Observation

/// Navigation state for one `NavigationStack`: the pushed path, plus at most one sheet
/// and one full-screen cover, all expressed as the flow's `Route` values.
///
/// A coordinator owns the router and is the only thing that calls these methods.
/// Views bind to it through the flow view; screens never see it.
@MainActor
@Observable
final class Router<Route: Hashable & Identifiable> {
    var path: [Route] = []
    var sheet: Route?
    var cover: Route?

    init() {}

    func push(_ route: Route) {
        path.append(route)
    }

    func pop() {
        guard !path.isEmpty else { return }
        path.removeLast()
    }

    func popToRoot() {
        path.removeAll()
    }

    func present(_ route: Route) {
        sheet = route
    }

    func presentFullScreen(_ route: Route) {
        cover = route
    }

    /// Dismisses the top-most modal: the cover if one is showing, otherwise the sheet.
    func dismiss() {
        if cover != nil {
            cover = nil
        } else {
            sheet = nil
        }
    }

    /// Replaces the whole stack in one step. Use it for deep links and state restoration.
    func reset(to routes: [Route]) {
        sheet = nil
        cover = nil
        path = routes
    }
}
