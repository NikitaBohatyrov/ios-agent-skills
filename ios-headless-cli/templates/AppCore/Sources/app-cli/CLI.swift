import AppCoreFixtures
import AppCoreIntrospection
import Foundation

/// Plain-text, JSON-only interface over the Driver, for agents and scripts. No colours,
/// spinners or prompts: every command prints exactly one JSON object.
@MainActor
final class CLI {
    static let usage = """
    app-cli - drive AppCore headlessly (no simulator, no network)

    Usage:
      app-cli exec [--fixtures NAME] [--compact] "<command>" ["<command>" ...]
      app-cli run  [--fixtures NAME] [--compact] <scenario-file>   (one command per line, # comments)
      app-cli repl [--fixtures NAME]                               (commands on stdin, one JSON line out each)

    Commands:
      ls                          focused screen, its state as JSON and the actions it accepts
      do <action> [json]          run one action and wait for its effects; prints the new state
      expect <pointer> <json>     wait (2 s max) until the state value at a JSON pointer equals json
                                  e.g. expect /rows#count 3   expect /rows/0/title "Milk"
      expect-screen <Name>        wait (2 s max) until the focused screen is Name
      tree                        every node from the root to the focused one, with state
      reset [fixtures]            rebuild the app (optionally with another fixture set)
      fixtures                    list fixture sets
      help                        this text

    Exit status: 0 if every command succeeded, 1 otherwise. `run` stops at the first failure.
    """

    private var fixtures: FixtureSet
    private var session: BehaviorSession
    private let pretty: Bool

    init(fixtures: FixtureSet, pretty: Bool) {
        self.fixtures = fixtures
        self.session = BehaviorSession(fixtures: fixtures)
        self.pretty = pretty
    }

    /// Runs one command line and prints its JSON result. Returns false on failure.
    @discardableResult
    func execute(_ line: String, lineNumber: Int? = nil) async -> Bool {
        let trimmed = line.trimmingCharacters(in: .whitespaces)
        guard !trimmed.isEmpty, !trimmed.hasPrefix("#") else { return true }
        let (command, rest) = Self.split(trimmed)
        do {
            let result = try await run(command: command, argument: rest)
            print(JSON.serialize(result.merging(["ok": true]) { current, _ in current }, pretty: pretty))
            return true
        } catch {
            var failure: [String: Any] = ["ok": false, "command": trimmed, "error": "\(error)"]
            if let lineNumber { failure["line"] = lineNumber }
            print(JSON.serialize(failure, pretty: pretty))
            return false
        }
    }

    private func run(command: String, argument: String) async throws -> [String: Any] {
        let driver = session.driver
        switch command {
        case "ls":
            return try driver.listing()

        case "do":
            let (action, payload) = Self.split(argument)
            guard !action.isEmpty else { throw CLIError.usage("do <action> [json]") }
            try await driver.perform(action, json: payload.isEmpty ? nil : payload)
            return ["did": action, "screen": driver.screen, "state": try driver.stateObject()]

        case "expect":
            let (pointer, expected) = Self.split(argument)
            guard pointer.hasPrefix("/") || pointer.hasPrefix("#"), !expected.isEmpty else {
                throw CLIError.usage("expect <json-pointer> <json>, e.g. expect /rows/0/title \"Milk\"")
            }
            try await driver.expectValue(at: pointer, equals: expected)
            return ["expect": "\(pointer) == \(expected)", "screen": driver.screen]

        case "expect-screen":
            guard !argument.isEmpty else { throw CLIError.usage("expect-screen <Name>") }
            try await driver.expectScreen(argument)
            return ["screen": driver.screen]

        case "tree":
            return ["nodes": try driver.chain.map { node -> [String: Any] in
                let state = try JSON.parse(String(decoding: try node.stateJSON(), as: UTF8.self))
                return ["name": node.name, "state": state, "lends": node.lends.map(\.name)]
            }]

        case "reset":
            if !argument.isEmpty {
                guard let named = FixtureSet.named(argument) else {
                    throw CLIError.unknownFixtures(argument)
                }
                fixtures = named
            }
            session = BehaviorSession(fixtures: fixtures)
            return ["fixtures": fixtures.name, "screen": session.driver.screen]

        case "fixtures":
            return ["fixtures": FixtureSet.all.map(\.name), "current": fixtures.name]

        case "help":
            return ["usage": Self.usage]

        default:
            throw CLIError.unknownCommand(command)
        }
    }

    /// Network calls are a failure even if the app recovered from them.
    func finish() -> Bool {
        do {
            try session.finish()
            return true
        } catch {
            print(JSON.serialize(["ok": false, "error": "\(error)"], pretty: pretty))
            return false
        }
    }

    /// "do select {"id": 1}" -> ("do", "select {"id": 1}")
    static func split(_ text: String) -> (String, String) {
        let trimmed = text.trimmingCharacters(in: .whitespaces)
        guard let space = trimmed.firstIndex(of: " ") else { return (trimmed, "") }
        return (
            String(trimmed[..<space]),
            String(trimmed[trimmed.index(after: space)...]).trimmingCharacters(in: .whitespaces)
        )
    }
}

enum CLIError: Error, CustomStringConvertible {
    case usage(String)
    case unknownCommand(String)
    case unknownFixtures(String)

    var description: String {
        switch self {
        case .usage(let usage):
            "Usage: \(usage)"
        case .unknownCommand(let command):
            "Unknown command '\(command)'. Commands: ls, do, expect, expect-screen, tree, reset, fixtures, help"
        case .unknownFixtures(let name):
            "Unknown fixture set '\(name)'. Available: \(FixtureSet.all.map(\.name).joined(separator: ", "))"
        }
    }
}
