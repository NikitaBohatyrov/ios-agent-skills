import Foundation

/// Every URL the app understands, parsed once at the edge of the app.
///
/// `myapp://items/<uuid>` and `https://myapp.dev/items/<uuid>` both become `.item(id)`.
/// Register the custom scheme under URL Types in the target's Info, and the domain under
/// Associated Domains for universal links.
nonisolated enum DeepLink: Equatable, Sendable {
    case item(UUID)

    init?(url: URL) {
        var segments = url.pathComponents.filter { $0 != "/" }
        let scheme = url.scheme?.lowercased()
        if scheme != "https", scheme != "http", let host = url.host(), !host.isEmpty {
            // Custom scheme: myapp://items/<id> puts "items" in the host.
            segments.insert(host, at: 0)
        }
        guard segments.count == 2,
              segments[0] == "items",
              let id = UUID(uuidString: segments[1]) else {
            return nil
        }
        self = .item(id)
    }
}
