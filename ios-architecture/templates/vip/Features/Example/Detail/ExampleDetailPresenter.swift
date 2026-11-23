import Foundation

@MainActor
protocol ExampleDetailPresentationLogic: AnyObject {
    func presentLoad(response: ExampleDetail.Load.Response)
}

@MainActor
final class ExampleDetailPresenter: ExampleDetailPresentationLogic {
    weak var display: (any ExampleDetailDisplayLogic)?

    func presentLoad(response: ExampleDetail.Load.Response) {
        let content: ExampleDetail.Content
        switch response.result {
        case .success(let item):
            content = .loaded(
                title: item.title,
                detail: item.detail.isEmpty ? String(localized: "No description") : item.detail,
                updated: item.updatedAt.formatted(date: .abbreviated, time: .shortened)
            )
        case .failure(.notFound):
            content = .failed(message: String(localized: "This item no longer exists."))
        case .failure:
            content = .failed(message: String(localized: "Couldn't load this item. Try again."))
        }
        display?.displayLoad(viewModel: .init(content: content))
    }
}
