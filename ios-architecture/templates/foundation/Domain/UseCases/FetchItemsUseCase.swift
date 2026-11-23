import Foundation

/// One business operation: the items to show, in the order the product wants.
///
/// A use case earns its place when it holds a rule (sorting, filtering, combining
/// repositories, validation) or when several screens need the same operation.
/// For a plain pass-through read, a view model may call the repository directly.
nonisolated struct FetchItemsUseCase: Sendable {
    private let repository: any ItemRepository

    init(repository: any ItemRepository) {
        self.repository = repository
    }

    /// Newest first. The rule lives here, so every screen that lists items agrees.
    func callAsFunction() async throws -> [Item] {
        try await repository.items().sorted { $0.updatedAt > $1.updatedAt }
    }
}
