import SwiftUI

/// The app's root: switches between top-level flows and hosts the tabs.
///
/// Wire it from your `App` (the scaffold script prints this snippet with your names):
///
///     @main
///     struct MyApp: App {
///         @State private var coordinator: AppCoordinator
///
///         init() {
///             #if DEBUG
///             // `-mock YES` launches (UI tests, screenshots) run on in-memory data.
///             let useMocks = ProcessInfo.processInfo.arguments.contains("-mock")
///             let container: AppContainer = useMocks ? .mock() : .live()
///             #else
///             let container = AppContainer.live()
///             #endif
///             let onboarded = UserDefaults.standard.bool(forKey: AppCoordinator.onboardingKey)
///             _coordinator = State(initialValue: AppCoordinator(container: container, hasCompletedOnboarding: onboarded))
///         }
///
///         var body: some Scene {
///             WindowGroup {
///                 RootView(coordinator: coordinator)
///             }
///         }
///     }
struct RootView: View {
    @Bindable var coordinator: AppCoordinator

    var body: some View {
        Group {
            switch coordinator.flow {
            case .onboarding:
                OnboardingPlaceholder(onFinish: { coordinator.finishOnboarding() })
            case .main:
                TabView(selection: $coordinator.selectedTab) {
                    Tab("Items", systemImage: "list.bullet", value: AppTab.example) {
                        ExampleFlowView(coordinator: coordinator.example)
                    }
                    Tab("Settings", systemImage: "gear", value: AppTab.settings) {
                        NavigationStack {
                            ContentUnavailableView("Settings", systemImage: "gear")
                                .navigationTitle("Settings")
                        }
                    }
                }
            }
        }
        .onOpenURL { url in
            coordinator.handle(url)
        }
    }
}

/// Stand-in until an Onboarding feature exists.
private struct OnboardingPlaceholder: View {
    let onFinish: () -> Void

    var body: some View {
        ContentUnavailableView {
            Label("Welcome", systemImage: "hand.wave")
        } description: {
            Text("Replace this with the Onboarding feature.")
        } actions: {
            Button("Get started", action: onFinish)
                .buttonStyle(.borderedProminent)
        }
    }
}

#if DEBUG
#Preview {
    RootView(coordinator: AppCoordinator(container: .mock(), hasCompletedOnboarding: true))
}
#endif
