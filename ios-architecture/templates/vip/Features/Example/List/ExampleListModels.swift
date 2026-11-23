import Foundation

/// The values that cross each boundary of the list scene, grouped by use case:
/// View → Interactor `Request`, Interactor → Presenter `Response`, Presenter → View `ViewModel`.
enum ExampleList {
    enum Load {
        struct Request {}

        struct Response {
            let result: Result<[Item], DomainError>
        }

        struct ViewModel: Equatable {
            let content: Content
        }
    }

    enum Content: Equatable {
        case rows([Row])
        case empty(title: String, message: String)
        case failed(message: String)
    }

    struct Row: Identifiable, Equatable {
        let id: Item.ID
        let title: String
        let subtitle: String
    }
}
