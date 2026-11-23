import Foundation
import Observation

@MainActor
protocol ExampleDetailDisplayLogic: AnyObject {
    func displayLoad(viewModel: ExampleDetail.Load.ViewModel)
}

@MainActor
@Observable
final class ExampleDetailStore: ExampleDetailDisplayLogic {
    /// `nil` while loading.
    private(set) var content: ExampleDetail.Content?

    func displayLoad(viewModel: ExampleDetail.Load.ViewModel) {
        content = viewModel.content
    }
}
