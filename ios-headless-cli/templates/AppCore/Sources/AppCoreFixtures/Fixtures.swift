import AppCore
import Foundation

/// A named set of canned data and failures. Fixtures go in through constructors, never
/// patched mid-test, so each behaviour test states its whole world up front.
public struct FixtureSet: Sendable {
    public let name: String
    public var items: [Item]
    /// When set, every repository call fails with this error.
    public var failure: DomainError?

    public init(name: String, items: [Item], failure: DomainError? = nil) {
        self.name = name
        self.items = items
        self.failure = failure
    }

    public static let standard = FixtureSet(name: "standard", items: [
        Item(id: "item-1", title: "Milk", detail: "2 litres, semi-skimmed"),
        Item(id: "item-2", title: "Bread", detail: "Sourdough", isFavorite: true),
        Item(id: "item-3", title: "Coffee", detail: "Whole beans, medium roast"),
    ])

    public static let empty = FixtureSet(name: "empty", items: [])

    public static let offline = FixtureSet(name: "offline", items: [], failure: .offline)

    /// Every named set, for `app-cli --fixtures <name>`.
    public static let all: [FixtureSet] = [.standard, .empty, .offline]

    public static func named(_ name: String) -> FixtureSet? {
        all.first { $0.name == name }
    }
}

/// An in-memory `ItemRepository`. An actor, so concurrent effects can't corrupt it.
public actor FixtureItemRepository: ItemRepository {
    private var items: [Item]
    private let failure: DomainError?

    public init(_ fixtures: FixtureSet) {
        items = fixtures.items
        failure = fixtures.failure
    }

    public func items() async throws -> [Item] {
        if let failure { throw failure }
        return items
    }

    public func item(id: Item.ID) async throws -> Item {
        if let failure { throw failure }
        guard let item = items.first(where: { $0.id == id }) else { throw DomainError.notFound }
        return item
    }

    public func setFavorite(_ isFavorite: Bool, id: Item.ID) async throws -> Item {
        if let failure { throw failure }
        guard let index = items.firstIndex(where: { $0.id == id }) else { throw DomainError.notFound }
        items[index].isFavorite = isFavorite
        return items[index]
    }
}
