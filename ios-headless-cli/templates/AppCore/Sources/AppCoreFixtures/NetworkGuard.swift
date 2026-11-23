import Foundation
import Synchronization

/// Zero network in headless runs, enforced.
///
/// Fixtures replace every service at the edges, so a real request means a fixture is
/// missing. The guard fails such requests and remembers them, and `BehaviorSession.finish()`
/// fails the test, even if the app recovered from the error.
///
/// It covers `URLSession.shared` (via `URLProtocol.registerClass`) and any session built
/// from `NetworkGuard.configuration`. Live services should take their `URLSession` through
/// their initialiser, so hosts can hand them a guarded one.
public enum NetworkGuard {
    private static let attempts = Mutex<[String]>([])

    /// Registers the blocking protocol for the shared session. Safe to call repeatedly.
    public static func install() {
        URLProtocol.registerClass(BlockingURLProtocol.self)
    }

    /// A configuration whose sessions can't reach the network.
    public static var configuration: URLSessionConfiguration {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [BlockingURLProtocol.self]
        return configuration
    }

    /// URLs that something tried to load since the last `reset()`.
    public static var attemptedRequests: [String] {
        attempts.withLock { $0 }
    }

    public static func reset() {
        attempts.withLock { $0.removeAll() }
    }

    static func record(_ url: String) {
        attempts.withLock { $0.append(url) }
    }
}

final class BlockingURLProtocol: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool { true }

    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        NetworkGuard.record(request.url?.absoluteString ?? "<no url>")
        client?.urlProtocol(self, didFailWithError: URLError(.notConnectedToInternet))
    }

    override func stopLoading() {}
}
