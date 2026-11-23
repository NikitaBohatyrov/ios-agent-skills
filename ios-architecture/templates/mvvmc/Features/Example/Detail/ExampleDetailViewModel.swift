import Foundation
import Observation

/// State of the Example detail screen. Receives an identifier from its route and loads the
/// item itself, so the screen works the same from a list tap, a deep link or a restored path.
@MainActor
@Observable
final class ExampleDetailViewModel {
    enum State: Equatable {
        case loading
        case loaded(Content)
        case failed(message: String)
    }

    struct Content: Equatable {
        let title: String
        let detail: String
        let updated: String
    }

    private(set) var state: State = .loading

    private let itemID: Item.ID
    private let repository: any ItemRepository

    init(itemID: Item.ID, repository: any ItemRepository) {
        self.itemID = itemID
        self.repository = repository
    }

    func load() async {
        state = .loading
        do {
            let item = try await repository.item(id: itemID)
            state = .loaded(Content(
                title: item.title,
                detail: item.detail.isEmpty ? String(localized: "No description") : item.detail,
                updated: item.updatedAt.formatted(date: .abbreviated, time: .shortened)
            ))
        } catch is CancellationError {
            // Left before loading finished; the next appearance loads again.
        } catch DomainError.notFound {
            state = .failed(message: String(localized: "This item no longer exists."))
        } catch {
            state = .failed(message: String(localized: "Couldn't load this item. Try again."))
        }
    }
}
