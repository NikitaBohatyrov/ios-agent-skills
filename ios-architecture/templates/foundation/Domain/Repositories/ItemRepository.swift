import Foundation

/// Where items come from, as the domain sees it.
///
/// The protocol lives in Domain; implementations live in Data (`LiveItemRepository`)
/// and PreviewSupport (`MockItemRepository`). Methods throw `DomainError`
/// (or `CancellationError`), never transport or decoding errors.
nonisolated protocol ItemRepository: Sendable {
    func items() async throws -> [Item]
    func item(id: Item.ID) async throws -> Item
}
