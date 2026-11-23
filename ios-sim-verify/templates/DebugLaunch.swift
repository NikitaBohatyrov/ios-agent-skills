#if DEBUG
import SwiftUI

/// Open any screen directly from the command line, with mock data, so an agent (or you)
/// can verify it in one launch instead of tapping through the app:
///
///     xcrun simctl launch booted <bundle id> -screen TripDetail -mock YES
///     scripts/run.sh   -screen TripDetail -mock YES
///     scripts/shots.sh trip-detail -screen TripDetail -mock YES
///
/// Launch arguments of the form `-key value` land in UserDefaults' argument domain,
/// so no parsing is needed. Compiled into DEBUG builds only.
enum DebugLaunch {
    /// Name passed with `-screen`, e.g. "TripDetail".
    static var screen: String? { UserDefaults.standard.string(forKey: "screen") }

    /// `-mock YES` → use mock services/data everywhere.
    static var useMocks: Bool { UserDefaults.standard.bool(forKey: "mock") }

    /// Register every top-level screen here, built with mock data.
    /// Keep names identical to the Figma frame names without spaces.
    @MainActor
    static let screens: [String: () -> AnyView] = [
        // Replace with real screens, e.g.
        // "Home": { AnyView(HomeView(model: .mock)) },
        // "TripDetail": { AnyView(NavigationStack { TripDetailView(trip: .mock) }) },
        "Placeholder": { AnyView(Text("Register screens in DebugLaunch.screens")) },
    ]

    /// Wrap the app's root: shows the requested screen when `-screen` is set.
    @MainActor
    @ViewBuilder
    static func root<Content: View>(@ViewBuilder _ normal: () -> Content) -> some View {
        if let name = screen, let make = screens[name] {
            make()
        } else {
            normal()
        }
    }
}

// Usage in the App:
//
// @main
// struct MyApp: App {
//     var body: some Scene {
//         WindowGroup {
//             #if DEBUG
//             DebugLaunch.root { RootView() }
//             #else
//             RootView()
//             #endif
//         }
//     }
// }
#endif
