import AppCore
import AppCoreIntrospection
import Foundation

/// The headless composition root: builds the same `AppRoot` the iOS app builds, with
/// fixtures in place of live services. The CLI and behaviour tests both start here.
@MainActor
public enum HeadlessHost {
    public static func makeApp(_ fixtures: FixtureSet) -> AppRoot {
        AppRoot(dependencies: AppRoot.Dependencies(
            itemRepository: FixtureItemRepository(fixtures)
        ))
    }
}

/// One behaviour-test (or CLI) session: network guard on, app built from fixtures, a Driver
/// over its tree.
@MainActor
public final class BehaviorSession {
    public let app: AppRoot
    public let driver: Driver

    public init(fixtures: FixtureSet = .standard) {
        NetworkGuard.install()
        NetworkGuard.reset()
        app = HeadlessHost.makeApp(fixtures)
        driver = Driver(root: app)
    }

    /// Call at the end of every test: fails if anything tried to reach the network.
    public func finish() throws {
        let attempted = NetworkGuard.attemptedRequests
        if !attempted.isEmpty {
            throw NetworkGuardError.requestsAttempted(attempted)
        }
    }
}

public enum NetworkGuardError: Error, CustomStringConvertible {
    case requestsAttempted([String])

    public var description: String {
        switch self {
        case .requestsAttempted(let urls):
            "Network access in a headless run (add a fixture instead): \(urls.joined(separator: ", "))"
        }
    }
}
