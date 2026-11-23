import Foundation

/// The values that cross each boundary of the detail scene.
enum ExampleDetail {
    enum Load {
        struct Request {}

        struct Response {
            let result: Result<Item, DomainError>
        }

        struct ViewModel: Equatable {
            let content: Content
        }
    }

    enum Content: Equatable {
        case loaded(title: String, detail: String, updated: String)
        case failed(message: String)
    }
}
