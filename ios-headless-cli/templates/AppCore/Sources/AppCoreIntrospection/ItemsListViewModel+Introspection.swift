import AppCore
import Foundation

/// Payload for `do select {"id": "item-1"}`.
public struct SelectItemInput: IntrospectionInput {
    public let id: String
    public init(id: String) { self.id = id }
    public static let example = SelectItemInput(id: "item-1")
}

extension ItemsListViewModel: Introspectable {
    public var introspection: IntrospectionNode {
        screenNode("ItemsList", actions: [
            .action("onAppear", "The screen appears (loads once)") { self.send(.onAppear) },
            .action("refresh", "Pull to refresh") { self.send(.refresh) },
            .action("select", "Open an item", input: SelectItemInput.self) { self.send(.select(id: $0.id)) },
        ])
    }
}
