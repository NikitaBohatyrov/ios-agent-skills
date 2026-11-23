import Foundation
import Observation

/// The item detail screen: loads one item and toggles it as a favourite.
@MainActor
@Observable
public final class ItemDetailViewModel: HeadlessViewModel {
    public struct State: Equatable, Encodable {
        public enum Phase: String, Encodable, Sendable {
            case idle, loading, loaded, failed
        }

        public var phase: Phase = .idle
        public var title = ""
        public var detail = ""
        public var isFavorite = false
        /// True while a favourite change is saving; the toggle is disabled meanwhile.
        public var isSaving = false
        public var errorMessage: String?
    }

    public enum Action: Sendable {
        case onAppear
        case toggleFavorite
    }

    enum Message {
        case view(Action)
        case loaded(Item)
        case saved(Item)
        case failed(DomainError)
    }

    public let itemID: Item.ID
    public private(set) var state = State()

    private let repository: any ItemRepository

    public init(itemID: Item.ID, repository: any ItemRepository) {
        self.itemID = itemID
        self.repository = repository
    }

    @discardableResult
    public func send(_ action: Action) -> Task<Void, Never> {
        receive(.view(action))
    }

    private func receive(_ message: Message) -> Task<Void, Never> {
        update(message).start(feeding: receive)
    }

    func update(_ message: Message) -> Effect<Message> {
        switch message {
        case .view(.onAppear):
            guard state.phase == .idle else { return .none }
            state.phase = .loading
            return .run { [repository, itemID] in
                do {
                    return .loaded(try await repository.item(id: itemID))
                } catch is CancellationError {
                    return nil
                } catch {
                    return .failed(error as? DomainError ?? .unexpected)
                }
            }

        case .view(.toggleFavorite):
            // Rule: one save at a time, and only once the item is on screen.
            guard state.phase == .loaded, !state.isSaving else { return .none }
            state.isSaving = true
            let newValue = !state.isFavorite
            return .run { [repository, itemID] in
                do {
                    return .saved(try await repository.setFavorite(newValue, id: itemID))
                } catch is CancellationError {
                    return nil
                } catch {
                    return .failed(error as? DomainError ?? .unexpected)
                }
            }

        case .loaded(let item), .saved(let item):
            state.phase = .loaded
            state.title = item.title
            state.detail = item.detail
            state.isFavorite = item.isFavorite
            state.isSaving = false
            state.errorMessage = nil
            return .none

        case .failed(let error):
            state.isSaving = false
            if state.phase != .loaded { state.phase = .failed }
            state.errorMessage = error == .notFound
                ? String(localized: "This item no longer exists.")
                : String(localized: "Something went wrong. Try again.")
            return .none
        }
    }
}
