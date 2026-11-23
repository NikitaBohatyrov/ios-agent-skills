import Foundation
import Observation

/// The items list screen in the headless shape: `State` out, `Action` in, one `update(_:)`.
///
/// Navigation is an output (`onSelect`): the screen says what happened, the flow decides
/// what comes next. No SwiftUI import, so this runs on macOS under `swift test` and `app-cli`.
@MainActor
@Observable
public final class ItemsListViewModel: HeadlessViewModel {
    public struct State: Equatable, Encodable {
        public enum Phase: String, Encodable, Sendable {
            case idle, loading, loaded, empty, failed
        }

        public var phase: Phase = .idle
        public var rows: [Row] = []
        public var errorMessage: String?
    }

    public struct Row: Identifiable, Equatable, Encodable, Sendable {
        public let id: Item.ID
        public let title: String
        public let isFavorite: Bool
    }

    /// Everything a user can do on this screen.
    public enum Action: Sendable {
        case onAppear
        case refresh
        case select(id: Item.ID)
    }

    /// Internal input: user actions plus results coming back from effects.
    enum Message {
        case view(Action)
        case loaded([Item])
        case failed(DomainError)
    }

    public private(set) var state = State()

    private let repository: any ItemRepository
    private let onSelect: @MainActor (Item.ID) -> Void

    public init(repository: any ItemRepository, onSelect: @escaping @MainActor (Item.ID) -> Void) {
        self.repository = repository
        self.onSelect = onSelect
    }

    @discardableResult
    public func send(_ action: Action) -> Task<Void, Never> {
        receive(.view(action))
    }

    private func receive(_ message: Message) -> Task<Void, Never> {
        update(message).start(feeding: receive)
    }

    /// The only place `state` changes. Business rules live here, never in views or nodes.
    func update(_ message: Message) -> Effect<Message> {
        switch message {
        case .view(.onAppear):
            // Loads once; coming back to the screen doesn't reload, pull to refresh does.
            guard state.phase == .idle else { return .none }
            state.phase = .loading
            return fetch()

        case .view(.refresh):
            if state.rows.isEmpty { state.phase = .loading }
            return fetch()

        case .view(.select(let id)):
            onSelect(id)
            return .none

        case .loaded(let items):
            state.rows = items.map { Row(id: $0.id, title: $0.title, isFavorite: $0.isFavorite) }
            state.phase = items.isEmpty ? .empty : .loaded
            state.errorMessage = nil
            return .none

        case .failed(let error):
            state.phase = .failed
            state.errorMessage = Self.message(for: error)
            return .none
        }
    }

    private func fetch() -> Effect<Message> {
        .run { [repository] in
            do {
                return .loaded(try await repository.items())
            } catch is CancellationError {
                return nil
            } catch {
                return .failed(error as? DomainError ?? .unexpected)
            }
        }
    }

    private static func message(for error: DomainError) -> String {
        switch error {
        case .offline: String(localized: "You're offline. Check your connection and try again.")
        case .unauthorized: String(localized: "Your session has expired. Sign in again.")
        case .notFound, .unexpected: String(localized: "Something went wrong. Try again.")
        }
    }
}
