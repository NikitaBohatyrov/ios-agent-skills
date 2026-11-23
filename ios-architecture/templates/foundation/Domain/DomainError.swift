import Foundation

/// The failures the app's business logic understands.
///
/// Data maps transport, HTTP and decoding errors into these (see `ErrorMapping.swift`),
/// so presentation code can turn each case into a helpful message without knowing
/// about URLSession or JSON. Cancellation is never mapped: it stays `CancellationError`.
nonisolated enum DomainError: Error, Equatable, Sendable {
    case offline
    case unauthorized
    case notFound
    case unexpected
}
