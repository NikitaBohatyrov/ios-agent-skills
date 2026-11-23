import AppCore
import Foundation

/// A value the CLI or a test sends as an action's payload. `example` is printed by `ls`
/// and in error messages, so an agent always knows the expected shape.
public protocol IntrospectionInput: Codable, Sendable {
    static var example: Self { get }
}

/// One thing a user can do, as tools see it: a stable name, a human title, and a closure
/// that decodes the payload and calls `send(_:)`. Never anything else.
@MainActor
public struct IntrospectionAction {
    public let name: String
    public let title: String
    /// Example JSON payload, or nil when the action takes no input.
    public let example: String?
    let perform: @MainActor (Data?) throws -> Task<Void, Never>

    /// An action without input.
    public static func action(
        _ name: String,
        _ title: String,
        _ perform: @escaping @MainActor () -> Task<Void, Never>
    ) -> IntrospectionAction {
        IntrospectionAction(name: name, title: title, example: nil) { _ in perform() }
    }

    /// An action whose JSON payload is decoded into `Input` before it reaches the view
    /// model. Malformed payloads fail here, with the example, and never reach `send(_:)`.
    public static func action<Input: IntrospectionInput>(
        _ name: String,
        _ title: String,
        input: Input.Type,
        _ perform: @escaping @MainActor (Input) -> Task<Void, Never>
    ) -> IntrospectionAction {
        let example = JSON.text(Input.example, pretty: false)
        return IntrospectionAction(name: name, title: title, example: example) { payload in
            guard let payload, !payload.isEmpty else {
                throw IntrospectionError.missingInput(action: name, example: example)
            }
            do {
                return perform(try JSONDecoder().decode(Input.self, from: payload))
            } catch {
                throw IntrospectionError.invalidInput(
                    action: name, example: example, reason: JSON.describe(error)
                )
            }
        }
    }
}

/// What tools see of one object in the app tree.
///
/// Rules (keep nodes boring, so they can be generated and never hide bugs):
/// 1. Everything a user can see is in `state`; everything a user can do is in `actions`.
/// 2. No conditionals. Business rules ("can't favourite while saving") live in `update(_:)`.
/// 3. Actions only call `send(_:)` (or a navigator's own method), never view model internals.
@MainActor
public struct IntrospectionNode {
    /// Stable screen or container id, e.g. "ItemsList". Tests and scripts match on it.
    public let name: String
    /// The object this node describes, so typed tests can reach the real `State`.
    public let subject: AnyObject?
    public let actions: [IntrospectionAction]
    /// Actions this container offers to whatever is focused below it ("back", "selectTab").
    public let lends: [IntrospectionAction]
    let encodeState: @MainActor () throws -> Data
    let childNode: @MainActor () -> IntrospectionNode?

    public init<State: Encodable>(
        name: String,
        subject: AnyObject? = nil,
        state: @escaping @MainActor () -> State,
        actions: [IntrospectionAction] = [],
        lends: [IntrospectionAction] = [],
        child: @escaping @MainActor () -> IntrospectionNode? = { nil }
    ) {
        self.name = name
        self.subject = subject
        self.actions = actions
        self.lends = lends
        self.encodeState = { try JSON.encoder(pretty: false).encode(state()) }
        self.childNode = child
    }

    /// The next node down: the presented or pushed screen, or the selected tab's flow.
    public var child: IntrospectionNode? { childNode() }

    /// The current state as compact JSON.
    public func stateJSON() throws -> Data { try encodeState() }
}

/// Anything that appears in the tree: view models, flows, navigators, the app root.
@MainActor
public protocol Introspectable: AnyObject {
    var introspection: IntrospectionNode { get }
}

extension HeadlessViewModel {
    /// The node for a screen: its state and actions; lends nothing; no child.
    public func screenNode(_ name: String, actions: [IntrospectionAction]) -> IntrospectionNode {
        IntrospectionNode(name: name, subject: self, state: { self.state }, actions: actions)
    }
}

/// An empty state for containers that show nothing of their own.
public struct NoState: Encodable, Sendable {
    public init() {}
}

public enum IntrospectionError: Error, CustomStringConvertible {
    case missingInput(action: String, example: String?)
    case invalidInput(action: String, example: String?, reason: String)

    public var description: String {
        switch self {
        case .missingInput(let action, let example):
            "Action '\(action)' needs a JSON payload, e.g. do \(action) \(example ?? "{}")"
        case .invalidInput(let action, let example, let reason):
            "Action '\(action)' got an invalid payload (\(reason)). Expected e.g. \(example ?? "{}")"
        }
    }
}
