import Foundation

/// The production `ItemRepository`: REST via `APIClient`, DTOs mapped to entities,
/// errors mapped to `DomainError`. Add caching or persistence here, behind the same protocol.
nonisolated struct LiveItemRepository: ItemRepository {
    private let client: APIClient

    init(client: APIClient) {
        self.client = client
    }

    func items() async throws -> [Item] {
        do {
            let dtos = try await client.send(Endpoint(path: "items"), as: [ItemDTO].self)
            return dtos.map { $0.toDomain() }
        } catch {
            throw DomainError.mapping(error)
        }
    }

    func item(id: Item.ID) async throws -> Item {
        do {
            let dto = try await client.send(Endpoint(path: "items/\(id.uuidString)"), as: ItemDTO.self)
            return dto.toDomain()
        } catch {
            throw DomainError.mapping(error)
        }
    }
}
