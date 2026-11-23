#if DEBUG
import Foundation

/// In-memory `ItemRepository` for previews, unit tests and `-mock YES` launches.
///
/// Configure the outcome and latency per preview or test:
/// `MockItemRepository(result: .failure(.offline))`, `MockItemRepository(latency: .seconds(2))`.
nonisolated struct MockItemRepository: ItemRepository {
    var result: Result<[Item], DomainError>
    var latency: Duration

    init(result: Result<[Item], DomainError> = .success(Item.samples), latency: Duration = .zero) {
        self.result = result
        self.latency = latency
    }

    func items() async throws -> [Item] {
        if latency > .zero {
            try await Task.sleep(for: latency)
        }
        return try result.get()
    }

    func item(id: Item.ID) async throws -> Item {
        guard let match = try await items().first(where: { $0.id == id }) else {
            throw DomainError.notFound
        }
        return match
    }
}

nonisolated extension Item {
    /// Fixed sample data: stable IDs and dates keep previews and tests deterministic.
    static let samples: [Item] = [
        Item(
            id: UUID(uuidString: "6F1C2A7E-0B1D-4C8A-9E55-1A2B3C4D5E01")!,
            title: "First item",
            detail: "A short description of the first item.",
            updatedAt: Date(timeIntervalSince1970: 1_760_000_000)
        ),
        Item(
            id: UUID(uuidString: "6F1C2A7E-0B1D-4C8A-9E55-1A2B3C4D5E02")!,
            title: "Second item",
            detail: "Another description, a little longer, to check how two lines wrap.",
            updatedAt: Date(timeIntervalSince1970: 1_760_086_400)
        ),
        Item(
            id: UUID(uuidString: "6F1C2A7E-0B1D-4C8A-9E55-1A2B3C4D5E03")!,
            title: "Third item",
            detail: "",
            updatedAt: Date(timeIntervalSince1970: 1_759_913_600)
        ),
    ]
}
#endif
