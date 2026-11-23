// swift-tools-version: 6.2
import PackageDescription

// AppCore: the app's logic as a plain Swift package that builds for iOS *and* macOS, so the
// same view models, navigation and services run headlessly from `swift test` and `app-cli`
// without Xcode, a simulator or a device.
//
//   AppCore               Domain, view models (headless shape), flows/navigation, deep links.
//                         Foundation + Observation only: no SwiftUI, UIKit, AppKit.
//   AppCoreIntrospection  Introspection runtime (nodes, Driver) + one `+Introspection`
//                         extension per view model / flow. The app never imports it.
//   AppCoreFixtures       Fixture services, named fixture sets, the network guard and the
//                         headless composition root (HeadlessHost). The app never imports it.
//   app-cli               `swift run app-cli exec "ls" "do refresh"` - drive the app from a shell.
//   BehaviorTests         Swift Testing journeys through the Driver: fast, no simulator.
//
// The iOS app target depends on the `AppCore` product only and keeps SwiftUI views,
// Keychain, push, camera and other platform services, injected into AppCore through protocols.
let package = Package(
    name: "AppCore",
    platforms: [.iOS(.v26), .macOS(.v15)],
    products: [
        .library(name: "AppCore", targets: ["AppCore"]),
        .executable(name: "app-cli", targets: ["app-cli"]),
    ],
    targets: [
        .target(name: "AppCore"),
        .target(name: "AppCoreIntrospection", dependencies: ["AppCore"]),
        .target(name: "AppCoreFixtures", dependencies: ["AppCore", "AppCoreIntrospection"]),
        .executableTarget(
            name: "app-cli",
            dependencies: ["AppCore", "AppCoreIntrospection", "AppCoreFixtures"]
        ),
        .testTarget(
            name: "BehaviorTests",
            dependencies: ["AppCore", "AppCoreIntrospection", "AppCoreFixtures"]
        ),
    ]
)
