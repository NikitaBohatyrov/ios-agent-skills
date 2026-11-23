import AppCore

/// Payload for `do setNotifications {"enabled": false}`.
public struct SetNotificationsInput: IntrospectionInput {
    public let enabled: Bool
    public init(enabled: Bool) { self.enabled = enabled }
    public static let example = SetNotificationsInput(enabled: false)
}

extension SettingsViewModel: Introspectable {
    public var introspection: IntrospectionNode {
        screenNode("Settings", actions: [
            .action("setNotifications", "Flip the notifications switch", input: SetNotificationsInput.self) {
                self.send(.setNotifications(enabled: $0.enabled))
            },
        ])
    }
}
