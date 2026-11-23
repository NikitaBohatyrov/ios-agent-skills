// swift-tools-version: 6.2
import PackageDescription

// One local package with a target per layer and per feature (Packages/Modules/Package.swift).
// The app target stays thin: App/ (composition root) and Resources/, depending on the
// feature products. Sources live in Sources/<Target>/ with the same inner folders as the
// single-target layout (Domain/Entities, Data/Network, ...).
//
// Dependency rule, enforced by the compiler here:
//   Feature -> Domain, Core, DesignSystem, PreviewSupport
//   DataLayer -> Domain   (not "Data": a module named Data collides with Foundation.Data)
//   Domain  -> nothing
// Features never depend on DataLayer or on each other. The app target depends on everything.

/// UI targets: main-actor by default, like a new Xcode 26 app target.
let uiSettings: [SwiftSetting] = [
    .defaultIsolation(MainActor.self),
    .enableUpcomingFeature("NonisolatedNonsendingByDefault"),
    .enableUpcomingFeature("InferIsolatedConformances"),
]

/// Non-UI targets: nonisolated by default; slow work is marked @concurrent.
let logicSettings: [SwiftSetting] = [
    .enableUpcomingFeature("NonisolatedNonsendingByDefault"),
]

let package = Package(
    name: "Modules",
    platforms: [.iOS(.v26)],
    products: [
        .library(name: "Domain", targets: ["Domain"]),
        .library(name: "DataLayer", targets: ["DataLayer"]),
        .library(name: "Core", targets: ["Core"]),
        .library(name: "DesignSystem", targets: ["DesignSystem"]),
        .library(name: "PreviewSupport", targets: ["PreviewSupport"]),
        .library(name: "ExampleFeature", targets: ["ExampleFeature"]),
    ],
    targets: [
        .target(name: "Domain", swiftSettings: logicSettings),
        .target(name: "DataLayer", dependencies: ["Domain"], swiftSettings: logicSettings),
        .target(name: "Core", swiftSettings: uiSettings),
        .target(name: "DesignSystem", swiftSettings: uiSettings),
        .target(name: "PreviewSupport", dependencies: ["Domain"], swiftSettings: logicSettings),
        .target(
            name: "ExampleFeature",
            dependencies: ["Domain", "Core", "DesignSystem", "PreviewSupport"],
            swiftSettings: uiSettings
        ),

        .testTarget(name: "DomainTests", dependencies: ["Domain", "PreviewSupport"], swiftSettings: logicSettings),
        .testTarget(name: "DataLayerTests", dependencies: ["DataLayer", "Domain"], swiftSettings: logicSettings),
        .testTarget(
            name: "ExampleFeatureTests",
            dependencies: ["ExampleFeature", "Domain", "PreviewSupport"],
            swiftSettings: uiSettings
        ),
    ]
)
