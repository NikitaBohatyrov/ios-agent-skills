import Foundation

/// Every destination of the Example flow, pushed or presented.
///
/// Routes carry identifiers, not models: the destination loads fresh data, and the path
/// stays small, `Hashable` and easy to restore. The coordinator decides whether a route
/// is pushed, shown as a sheet or as a full-screen cover.
nonisolated enum ExampleRoute: Hashable, Identifiable, Sendable {
    case detail(Item.ID)
    case about

    var id: Self { self }
}
