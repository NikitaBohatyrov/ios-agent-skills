import Observation

/// Navigation state for one stack: the pushed path, plus at most one sheet and one
/// full-screen cover, all expressed as the flow's `Route` values.
///
/// It lives in AppCore (no SwiftUI), so the CLI can walk the app without creating a view.
/// The SwiftUI flow view binds `NavigationStack(path: $flow.router.path)` to it.
@MainActor
@Observable
public final class Router<Route: Hashable & Identifiable> {
    public var path: [Route] = []
    public var sheet: Route?
    public var cover: Route?

    public init() {}

    /// The route on top: the cover, then the sheet, then the last pushed route.
    public var top: Route? { cover ?? sheet ?? path.last }

    /// Every route currently on screen, bottom to top.
    public var visible: [Route] { path + [sheet, cover].compactMap { $0 } }

    public func push(_ route: Route) { path.append(route) }

    public func present(_ route: Route) { sheet = route }

    public func presentFullScreen(_ route: Route) { cover = route }

    /// Closes the top-most thing: the cover, else the sheet, else pops one route.
    /// Does nothing at the root, so "back" is always safe to call.
    public func back() {
        if cover != nil {
            cover = nil
        } else if sheet != nil {
            sheet = nil
        } else if !path.isEmpty {
            path.removeLast()
        }
    }

    public func popToRoot() { path.removeAll() }

    /// Replaces the whole stack in one step. Use it for deep links and state restoration.
    public func reset(to routes: [Route]) {
        sheet = nil
        cover = nil
        path = routes
    }
}
