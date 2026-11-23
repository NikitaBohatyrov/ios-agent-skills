import Foundation

nonisolated extension DomainError {
    /// Translates whatever the transport or decoder threw into a domain error.
    ///
    /// Cancellation passes through as `CancellationError`, so view models can ignore it
    /// instead of showing "Couldn't load" when the user simply left the screen.
    static func mapping(_ error: any Error) -> any Error {
        if error is CancellationError || error is DomainError {
            return error
        }
        if let urlError = error as? URLError {
            switch urlError.code {
            case .cancelled:
                return CancellationError()
            case .notConnectedToInternet, .networkConnectionLost, .timedOut, .dataNotAllowed:
                return DomainError.offline
            default:
                return DomainError.unexpected
            }
        }
        if let apiError = error as? APIError, case .status(let code) = apiError {
            switch code {
            case 401, 403: return DomainError.unauthorized
            case 404: return DomainError.notFound
            default: return DomainError.unexpected
            }
        }
        return DomainError.unexpected
    }
}
