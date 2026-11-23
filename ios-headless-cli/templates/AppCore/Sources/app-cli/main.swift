import AppCoreFixtures
import Foundation

// Entry point: parse the mode and options, then feed commands to the CLI.
var arguments = Array(CommandLine.arguments.dropFirst())
let mode = arguments.isEmpty ? "help" : arguments.removeFirst()

var fixtures = FixtureSet.standard
var pretty = mode != "repl"
var commands: [String] = []
while !arguments.isEmpty {
    let argument = arguments.removeFirst()
    switch argument {
    case "--fixtures":
        guard let name = arguments.first, let named = FixtureSet.named(name) else {
            FileHandle.standardError.write(Data("Unknown or missing fixture set. Available: \(FixtureSet.all.map(\.name).joined(separator: ", "))\n".utf8))
            exit(2)
        }
        arguments.removeFirst()
        fixtures = named
    case "--compact":
        pretty = false
    case "--pretty":
        pretty = true
    default:
        commands.append(argument)
    }
}

let cli = CLI(fixtures: fixtures, pretty: pretty)
var succeeded = true

switch mode {
case "exec":
    for command in commands {
        succeeded = await cli.execute(command) && succeeded
    }

case "run":
    guard let path = commands.first, let text = try? String(contentsOfFile: path, encoding: .utf8) else {
        FileHandle.standardError.write(Data("run needs a readable scenario file\n".utf8))
        exit(2)
    }
    for (index, line) in text.components(separatedBy: .newlines).enumerated() {
        guard await cli.execute(line, lineNumber: index + 1) else {
            succeeded = false
            break
        }
    }

case "repl":
    while let line = readLine() {
        if line.trimmingCharacters(in: .whitespaces) == "quit" { break }
        succeeded = await cli.execute(line) && succeeded
    }

default:
    print(CLI.usage)
    exit(mode == "help" || mode == "--help" || mode == "-h" ? 0 : 2)
}

succeeded = cli.finish() && succeeded
exit(succeeded ? 0 : 1)
