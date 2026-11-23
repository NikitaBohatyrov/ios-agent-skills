import Foundation

/// Walks the introspection tree from the root to the focused node and runs actions on it.
///
/// The CLI and the behaviour tests both use it, so a test reads like a transcript of CLI
/// commands: what the user did and what they saw. Only the deepest node (the top of the
/// stack, the presented sheet) is focused, plus whatever its ancestors lend it.
@MainActor
public final class Driver {
    private let root: any Introspectable

    public init(root: any Introspectable) {
        self.root = root
    }

    /// Root-to-leaf chain. The last node is focused.
    public var chain: [IntrospectionNode] {
        var nodes = [root.introspection]
        while nodes.count < 64, let child = nodes[nodes.count - 1].child {
            nodes.append(child)
        }
        return nodes
    }

    public var focused: IntrospectionNode { chain[chain.count - 1] }

    /// The focused screen's name, e.g. "ItemDetail".
    public var screen: String { focused.name }

    /// Names from the root to the focused node, e.g. ["App", "ItemsFlow", "ItemDetail"].
    public var path: [String] { chain.map(\.name) }

    /// The focused node's actions, then actions lent by ancestors, nearest first.
    /// A name appears once: the closest definition wins.
    public var availableActions: [IntrospectionAction] {
        let nodes = chain
        var seen = Set<String>()
        var result: [IntrospectionAction] = []
        for action in nodes[nodes.count - 1].actions where seen.insert(action.name).inserted {
            result.append(action)
        }
        for node in nodes.dropLast().reversed() {
            for action in node.lends where seen.insert(action.name).inserted {
                result.append(action)
            }
        }
        return result
    }

    // MARK: Acting

    /// Runs an action by name with an optional JSON payload and waits until every effect it
    /// started has finished. Throws if the focused screen doesn't offer the action.
    public func perform(_ name: String, json: String? = nil) async throws {
        let available = availableActions
        guard let action = available.first(where: { $0.name == name }) else {
            throw DriverError.unknownAction(name: name, screen: screen, available: available.map(\.name))
        }
        let task = try action.perform(json.map { Data($0.utf8) })
        await task.value
    }

    /// Runs an action with a typed payload (encoded to JSON first, like the CLI would).
    public func perform(_ name: String, _ input: some Encodable) async throws {
        try await perform(name, json: JSON.text(input, pretty: false))
    }

    // MARK: Looking

    /// The focused node's state as JSON text.
    public func stateJSON(pretty: Bool = true) throws -> String {
        JSON.serialize(try stateObject(), pretty: pretty)
    }

    /// The focused node's state as a JSONSerialization value.
    public func stateObject() throws -> Any {
        try JSON.parse(String(decoding: try focused.stateJSON(), as: UTF8.self))
    }

    /// A value inside the focused state by JSON pointer, e.g. "/rows/0/title" or "/rows#count".
    public func value(at pointer: String) throws -> Any? {
        JSON.value(at: pointer, in: try stateObject())
    }

    /// The focused node's subject, typed, for tests that want the real `State`.
    public func focused<Subject>(as type: Subject.Type) throws -> Subject {
        guard let subject = focused.subject as? Subject else {
            throw DriverError.wrongScreen(
                expected: "\(Subject.self)", actual: screen, state: (try? stateJSON(pretty: false)) ?? ""
            )
        }
        return subject
    }

    /// Everything `ls` prints: screen, path, state and available actions.
    public func listing() throws -> [String: Any] {
        let own = Set(focused.actions.map(\.name))
        return [
            "screen": screen,
            "path": path,
            "state": try stateObject(),
            "actions": availableActions.map { action -> [String: Any] in
                var entry: [String: Any] = ["name": action.name, "title": action.title]
                if let example = action.example, let parsed = try? JSON.parse(example) {
                    entry["example"] = parsed
                }
                if !own.contains(action.name) { entry["lent"] = true }
                return entry
            },
        ]
    }

    // MARK: Waiting

    /// Waits until the focused screen is `name`. Most actions settle before `perform`
    /// returns; this covers effects that finish later (timers, streams).
    public func expectScreen(_ name: String, timeout: Duration = .seconds(2)) async throws {
        try await waitUntil("screen is \(name)", timeout: timeout) { self.screen == name }
    }

    /// Waits until the value at `pointer` in the focused state equals `expected` (JSON text).
    public func expectValue(at pointer: String, equals expected: String, timeout: Duration = .seconds(2)) async throws {
        let want = try JSON.parse(expected)
        try await waitUntil("\(pointer) == \(expected)", timeout: timeout) {
            JSON.equal(try self.value(at: pointer), want)
        }
    }

    /// Polls `condition` until it holds or `timeout` passes, then fails with the last state
    /// seen, so the failure explains itself without a debugger. No fixed sleeps.
    public func waitUntil(
        _ description: String,
        timeout: Duration = .seconds(2),
        _ condition: () throws -> Bool
    ) async throws {
        let clock = ContinuousClock()
        let deadline = clock.now.advanced(by: timeout)
        while true {
            if (try? condition()) == true { return }
            if clock.now >= deadline {
                let actual = (try? value(atDescription: description)) ?? nil
                throw DriverError.timeout(
                    expectation: description,
                    screen: screen,
                    actual: actual,
                    state: (try? stateJSON(pretty: false)) ?? "<unencodable>"
                )
            }
            try await Task.sleep(for: .milliseconds(10))
        }
    }

    /// For "/pointer == value" expectations, the actual value at the pointer, as JSON text.
    private func value(atDescription description: String) throws -> String? {
        guard description.hasPrefix("/"), let pointer = description.components(separatedBy: " == ").first else {
            return nil
        }
        return try value(at: pointer).map { JSON.serialize($0, pretty: false) } ?? "null"
    }
}

public enum DriverError: Error, CustomStringConvertible {
    case unknownAction(name: String, screen: String, available: [String])
    case wrongScreen(expected: String, actual: String, state: String)
    case timeout(expectation: String, screen: String, actual: String?, state: String)

    public var description: String {
        switch self {
        case .unknownAction(let name, let screen, let available):
            "'\(name)' is not available on \(screen). Available: \(available.joined(separator: ", "))"
        case .wrongScreen(let expected, let actual, let state):
            "Expected the focused screen to be \(expected) but it is \(actual). State: \(state)"
        case .timeout(let expectation, let screen, let actual, let state):
            "Timed out waiting for \(expectation) on \(screen)"
                + (actual.map { " (actual: \($0))" } ?? "")
                + ". Last state: \(state)"
        }
    }
}
