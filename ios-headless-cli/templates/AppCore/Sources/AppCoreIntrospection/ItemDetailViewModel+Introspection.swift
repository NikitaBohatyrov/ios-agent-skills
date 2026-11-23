import AppCore

extension ItemDetailViewModel: Introspectable {
    public var introspection: IntrospectionNode {
        screenNode("ItemDetail", actions: [
            .action("onAppear", "The screen appears (loads the item)") { self.send(.onAppear) },
            .action("toggleFavorite", "Tap the favourite button") { self.send(.toggleFavorite) },
        ])
    }
}
