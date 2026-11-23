import Foundation

@MainActor
protocol ExampleDetailBusinessLogic: AnyObject, Sendable {
    func load(request: ExampleDetail.Load.Request) async
}

/// Loads the item named by the route. The identifier arrives through the configurator,
/// so the scene works the same from a list tap, a deep link or a restored path.
@MainActor
final class ExampleDetailInteractor: ExampleDetailBusinessLogic {
    private let itemID: Item.ID
    private let repository: any ItemRepository
    private let presenter: any ExampleDetailPresentationLogic

    init(itemID: Item.ID, repository: any ItemRepository, presenter: any ExampleDetailPresentationLogic) {
        self.itemID = itemID
        self.repository = repository
        self.presenter = presenter
    }

    func load(request: ExampleDetail.Load.Request) async {
        do {
            let item = try await repository.item(id: itemID)
            presenter.presentLoad(response: .init(result: .success(item)))
        } catch is CancellationError {
            // Left before loading finished; the next appearance loads again.
        } catch {
            presenter.presentLoad(response: .init(result: .failure(error as? DomainError ?? .unexpected)))
        }
    }
}
