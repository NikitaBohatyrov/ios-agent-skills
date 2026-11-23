import Observation

/// A screen with no service: state and actions only. Shows that small screens follow the
/// same shape, so tools treat every screen alike.
@MainActor
@Observable
public final class SettingsViewModel: HeadlessViewModel {
    public struct State: Equatable, Encodable {
        public var notificationsEnabled = true
    }

    public enum Action: Sendable {
        case setNotifications(enabled: Bool)
    }

    public private(set) var state = State()

    public init() {}

    @discardableResult
    public func send(_ action: Action) -> Task<Void, Never> {
        switch action {
        case .setNotifications(let enabled):
            state.notificationsEnabled = enabled
        }
        return Task {}
    }
}
