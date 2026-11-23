import Foundation

/// The wire format of an item, exactly as the API sends it.
///
/// DTOs absorb API naming and optionality so entities don't have to. Mapping happens here,
/// in Data, and nothing outside Data ever sees a DTO.
nonisolated struct ItemDTO: Codable, Sendable {
    let id: UUID
    let title: String
    let body: String?
    let updatedAt: Date

    func toDomain() -> Item {
        Item(id: id, title: title, detail: body ?? "", updatedAt: updatedAt)
    }
}
