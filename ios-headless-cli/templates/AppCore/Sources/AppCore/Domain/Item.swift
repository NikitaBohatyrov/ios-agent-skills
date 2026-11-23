import Foundation

/// A domain entity: a plain value the app reasons about.
///
/// String identifiers keep CLI payloads and fixtures readable (`{"id": "item-1"}`).
public struct Item: Identifiable, Hashable, Sendable {
    public let id: String
    public var title: String
    public var detail: String
    public var isFavorite: Bool

    public init(id: String, title: String, detail: String, isFavorite: Bool = false) {
        self.id = id
        self.title = title
        self.detail = detail
        self.isFavorite = isFavorite
    }
}

/// Where items come from, as the domain sees it. The app injects a live implementation;
/// the CLI and tests inject fixtures. Methods throw `DomainError` or `CancellationError`.
public protocol ItemRepository: Sendable {
    func items() async throws -> [Item]
    func item(id: Item.ID) async throws -> Item
    func setFavorite(_ isFavorite: Bool, id: Item.ID) async throws -> Item
}

/// The failures the app's business logic understands.
public enum DomainError: Error, Equatable, Sendable {
    case offline
    case unauthorized
    case notFound
    case unexpected
}
