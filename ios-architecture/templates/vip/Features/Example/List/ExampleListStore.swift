import Foundation
import Observation

@MainActor
protocol ExampleListDisplayLogic: AnyObject {
    func displayLoad(viewModel: ExampleList.Load.ViewModel)
}

/// The view's state.
///
/// In UIKit Clean Swift the view controller implements the display logic. In SwiftUI an
/// observable store does: the presenter writes to it and the view re-renders.
@MainActor
@Observable
final class ExampleListStore: ExampleListDisplayLogic {
    /// `nil` until the first result arrives; the view shows a spinner until then.
    private(set) var content: ExampleList.Content?

    func displayLoad(viewModel: ExampleList.Load.ViewModel) {
        content = viewModel.content
    }
}
