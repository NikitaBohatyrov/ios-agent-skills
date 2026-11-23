import Foundation

/// One assembled VIP cycle: View → Interactor → Presenter → Store → View.
///
/// The view keeps the scene in `@State`, so the cycle is created once and survives re-renders.
/// Holding the parts together here is what keeps the presenter's weak `display` pointing at the
/// store the view is actually observing.
@MainActor
final class ExampleListScene {
    let store: ExampleListStore
    let interactor: any ExampleListBusinessLogic
    let router: any ExampleListRoutingLogic

    init(
        store: ExampleListStore,
        interactor: any ExampleListBusinessLogic,
        router: any ExampleListRoutingLogic
    ) {
        self.store = store
        self.interactor = interactor
        self.router = router
    }
}

/// Builds and wires the list scene. The coordinator calls it; nothing else does.
@MainActor
enum ExampleListConfigurator {
    static func make(
        fetchItems: FetchItemsUseCase,
        showDetail: @escaping (Item.ID) -> Void,
        showAbout: @escaping () -> Void
    ) -> ExampleListScene {
        let store = ExampleListStore()
        let presenter = ExampleListPresenter()
        presenter.display = store
        let interactor = ExampleListInteractor(presenter: presenter, fetchItems: fetchItems)
        let router = ExampleListRouter(showDetail: showDetail, showAbout: showAbout)
        return ExampleListScene(store: store, interactor: interactor, router: router)
    }
}
