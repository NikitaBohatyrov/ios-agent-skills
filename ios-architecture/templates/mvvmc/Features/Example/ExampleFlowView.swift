import SwiftUI

/// Hosts the Example flow's `NavigationStack` and binds it to the coordinator's router.
///
/// Every destination, pushed or modal, is built by the same factory (`view(for:)`),
/// so a route can move from push to sheet by changing one line in the coordinator.
struct ExampleFlowView: View {
    let coordinator: ExampleCoordinator

    var body: some View {
        @Bindable var router = coordinator.router

        NavigationStack(path: $router.path) {
            coordinator.makeRoot()
                .navigationDestination(for: ExampleRoute.self) { route in
                    coordinator.view(for: route)
                }
        }
        .sheet(item: $router.sheet) { route in
            NavigationStack {
                coordinator.view(for: route)
            }
        }
        .fullScreenCover(item: $router.cover) { route in
            NavigationStack {
                coordinator.view(for: route)
            }
        }
    }
}

#if DEBUG
#Preview {
    ExampleFlowView(coordinator: ExampleCoordinator(dependencies: .mock))
}
#endif
