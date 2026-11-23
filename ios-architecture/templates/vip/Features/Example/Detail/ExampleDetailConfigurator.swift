import Foundation

/// The assembled detail cycle. This scene doesn't navigate, so it has no router;
/// add one (see the list scene) when it needs to.
@MainActor
final class ExampleDetailScene {
    let store: ExampleDetailStore
    let interactor: any ExampleDetailBusinessLogic

    init(store: ExampleDetailStore, interactor: any ExampleDetailBusinessLogic) {
        self.store = store
        self.interactor = interactor
    }
}

@MainActor
enum ExampleDetailConfigurator {
    static func make(itemID: Item.ID, repository: any ItemRepository) -> ExampleDetailScene {
        let store = ExampleDetailStore()
        let presenter = ExampleDetailPresenter()
        presenter.display = store
        let interactor = ExampleDetailInteractor(itemID: itemID, repository: repository, presenter: presenter)
        return ExampleDetailScene(store: store, interactor: interactor)
    }
}
