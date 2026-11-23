import Foundation
import Observation

/// The app's top-level flows.
nonisolated enum AppFlow: Equatable, Sendable {
    case onboarding
    case main
}

/// Tabs of the main flow. Each tab has its own coordinator and its own `NavigationStack`.
nonisolated enum AppTab: Hashable, Sendable {
    case example
    case settings
}

/// Owns top-level state: which flow is showing, the selected tab, and the child coordinators.
///
/// Child coordinators are created once here and live as long as the app, so each tab keeps
/// its navigation stack when the user switches tabs. Cross-feature navigation happens here:
/// a feature reports an output (`onOpenSettings`), and this coordinator decides what it means.
@MainActor
@Observable
final class AppCoordinator {
    /// UserDefaults key for "the user has finished onboarding".
    static let onboardingKey = "hasCompletedOnboarding"

    var flow: AppFlow
    var selectedTab: AppTab = .example

    let example: ExampleCoordinator

    init(container: AppContainer, hasCompletedOnboarding: Bool) {
        flow = hasCompletedOnboarding ? .main : .onboarding
        example = ExampleCoordinator(dependencies: container.example)
        example.onOpenSettings = { [weak self] in
            self?.selectedTab = .settings
        }
    }

    func finishOnboarding() {
        UserDefaults.standard.set(true, forKey: Self.onboardingKey)
        flow = .main
    }

    /// Routes a URL (custom scheme or universal link) to the right tab and screen.
    func handle(_ url: URL) {
        guard let link = DeepLink(url: url) else { return }
        flow = .main
        switch link {
        case .item(let id):
            selectedTab = .example
            example.showItem(id: id)
        }
    }
}
