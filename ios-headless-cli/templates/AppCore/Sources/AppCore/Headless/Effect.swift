/// Work that `update(_:)` asks for after changing state, usually one service call whose
/// result comes back as the next message.
///
/// Effects keep `update(_:)` synchronous and the only place state changes: the async part
/// runs here, and its outcome re-enters `update(_:)` as a message.
public struct Effect<Message> {
    let operation: (@MainActor () async -> Message?)?

    /// Nothing to do after this update.
    public static var none: Effect { Effect(operation: nil) }

    /// Runs `operation`, then feeds the message it returns (if any) back into `update(_:)`.
    /// Return `nil` to end the chain, for example after cancellation.
    public static func run(_ operation: @escaping @MainActor () async -> Message?) -> Effect {
        Effect(operation: operation)
    }
}

extension Effect {
    /// Starts the effect and keeps feeding resulting messages into `receive` until the chain
    /// ends. The returned task finishes when the whole chain has finished, which is what
    /// `send(_:)` hands back to callers.
    @MainActor
    public func start(
        feeding receive: @escaping @MainActor (Message) -> Task<Void, Never>
    ) -> Task<Void, Never> {
        guard let operation else { return Task {} }
        return Task {
            guard let next = await operation() else { return }
            await receive(next).value
        }
    }
}
