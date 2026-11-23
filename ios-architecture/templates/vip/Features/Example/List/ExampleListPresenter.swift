import Foundation

@MainActor
protocol ExampleListPresentationLogic: AnyObject {
    func presentLoad(response: ExampleList.Load.Response)
}

/// Turns business results into display-ready values: rows, formatted dates, localized messages.
///
/// It holds the display weakly. The view's store owns the cycle's lifetime, so the presenter
/// never keeps a screen alive.
@MainActor
final class ExampleListPresenter: ExampleListPresentationLogic {
    weak var display: (any ExampleListDisplayLogic)?

    func presentLoad(response: ExampleList.Load.Response) {
        let content: ExampleList.Content
        switch response.result {
        case .success(let items) where items.isEmpty:
            content = .empty(
                title: String(localized: "Nothing here yet"),
                message: String(localized: "New items will appear here.")
            )
        case .success(let items):
            content = .rows(items.map { item in
                ExampleList.Row(
                    id: item.id,
                    title: item.title,
                    subtitle: item.updatedAt.formatted(.relative(presentation: .named))
                )
            })
        case .failure(.offline):
            content = .failed(message: String(localized: "You're offline. Check your connection and try again."))
        case .failure(.unauthorized):
            content = .failed(message: String(localized: "Your session has expired. Sign in again."))
        case .failure:
            content = .failed(message: String(localized: "Something went wrong. Try again."))
        }
        display?.displayLoad(viewModel: .init(content: content))
    }
}
