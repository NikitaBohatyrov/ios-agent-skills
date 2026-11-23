import Observation

/// The one shape every screen's view model follows, so a SwiftUI view, a behaviour test and
/// the CLI all drive it the same way: read `state`, call `send(_:)`.
///
/// - `State`: everything the screen shows. `Encodable`, so tools can print it as JSON.
///   If a user can see it, it is in `State`.
/// - `Action`: everything a user can do on the screen. The only public input.
/// - Inside the view model (not part of this protocol): an internal `Message` enum
///   (`.view(Action)` plus service results) and one `update(_:)` that is the only place
///   `state` changes. See `templates/.../ItemsListViewModel.swift`.
///
/// `send(_:)` returns the task running the action's effects. Callers that care
/// (`.refreshable`, tests, the CLI) await the whole chain; everyone else ignores it.
@MainActor
public protocol HeadlessViewModel: AnyObject, Observable {
    associatedtype State: Encodable & Equatable
    associatedtype Action

    var state: State { get }

    @discardableResult
    func send(_ action: Action) -> Task<Void, Never>
}
